"""Offline-ready, idempotent command to seed official Grade 9 curriculum & rich Question Bank.

Reads all JSON files under `backend/academic/seed_data/official_curriculum/grade9/`
(or a single subject via `--subject <name_part>`). Zero internet calls, zero deletes,
safe to run repeatedly on both development and offline production servers.
"""

from __future__ import annotations

import json
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.core.management.color import no_style
from django.db import connection, transaction
from django.utils import timezone

from academic.models.schools.SchoolClassSubject import SchoolClassSubject
from academic.models.schools.SchoolClassTrack import SchoolClassTrack
from academic.models.schools.SchoolLearningOutcome import SchoolLearningOutcome
from academic.models.schools.SchoolLesson import SchoolLesson
from academic.models.schools.SchoolSubject import SchoolSubject
from academic.models.schools.SchoolUnit import SchoolUnit
from academic.models.universities.UniversitySemester import UniversitySemester
from academic.utils.ordering import get_next_order
from bank.models.AdvancedQuestionStructures import (
    BlankAnswer,
    CaseStudySubQuestion,
    MatchingPair,
    OrderingItem,
)
from bank.models.Answer import Answer
from bank.models.Question import Question

SEED_DIR = Path(__file__).resolve().parents[2] / "seed_data" / "official_curriculum" / "grade9"


class Command(BaseCommand):
    help = "Seed official Grade 9 curriculum (units, lessons, outcomes) and approved multi-type questions from local JSON."

    def add_arguments(self, parser):
        parser.add_argument(
            "--subject",
            type=str,
            default="",
            help="Filter JSON filenames containing this substring (e.g. 'islamic').",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate JSON and simulate counts without writing to PostgreSQL.",
        )

    def handle(self, *args, **options):
        if not SEED_DIR.is_dir():
            self.stderr.write(self.style.ERROR(f"Seed directory not found: {SEED_DIR}"))
            return

        pattern = f"*{options['subject'].strip()}*.json" if options["subject"].strip() else "*.json"
        files = sorted(SEED_DIR.glob(pattern))
        if not files:
            self.stderr.write(self.style.WARNING(f"No JSON seed files matched '{pattern}' in {SEED_DIR}"))
            return

        self._sync_sequences()
        dry_run = bool(options["dry_run"])
        reviewer = get_user_model().objects.filter(is_superuser=True).order_by("id").first()
        stats = {
            "files": 0,
            "units_created": 0,
            "lessons_created": 0,
            "outcomes_created": 0,
            "questions_created": 0,
            "questions_existing": 0,
            "answers_created": 0,
            "advanced_created": 0,
        }

        with transaction.atomic():
            for fp in files:
                data = json.loads(fp.read_text(encoding="utf-8"))
                self._seed_file(data, reviewer=reviewer, stats=stats)
                stats["files"] += 1
                self.stdout.write(self.style.SUCCESS(f"Processed: {fp.name}"))

            if dry_run:
                transaction.set_rollback(True)
                self.stdout.write(self.style.WARNING("DRY-RUN enabled — rolled back all database changes."))

        self.stdout.write(
            self.style.SUCCESS(
                f"DONE ({'DRY-RUN' if dry_run else 'COMMITTED'}): "
                f"files={stats['files']} | units+={stats['units_created']} | "
                f"lessons+={stats['lessons_created']} | outcomes+={stats['outcomes_created']} | "
                f"questions+={stats['questions_created']} (existing={stats['questions_existing']}) | "
                f"answers+={stats['answers_created']} | advanced_structures+={stats['advanced_created']}"
            )
        )

    def _sync_sequences(self):
        if connection.vendor != "postgresql":
            return
        models = [
            SchoolSubject, SchoolClassSubject, SchoolUnit, SchoolLesson,
            SchoolLearningOutcome, Question, Answer, MatchingPair,
            OrderingItem, BlankAnswer, CaseStudySubQuestion,
        ]
        sqls = connection.ops.sequence_reset_sql(no_style(), models)
        if sqls:
            with connection.cursor() as cursor:
                for sql in sqls:
                    cursor.execute(sql)

    def _resolve_semester(self, sem_cfg: dict) -> UniversitySemester:
        sem = UniversitySemester.objects.filter(name_ar=sem_cfg["name_ar"], is_deleted=False).first()
        if sem:
            return sem
        order_hint = int(sem_cfg.get("order_hint") or 1)
        sem = UniversitySemester.objects.filter(is_deleted=False).order_by("order", "id")
        if sem.count() >= order_hint:
            return list(sem)[order_hint - 1]
        next_sem_order = order_hint
        if UniversitySemester.objects.filter(order=next_sem_order, is_deleted=False).exists():
            next_sem_order = get_next_order(UniversitySemester, "order")
        return UniversitySemester.objects.create(
            name_ar=sem_cfg["name_ar"],
            name_en=sem_cfg.get("name_en") or sem_cfg["name_ar"],
            order=next_sem_order,
            is_active=True,
        )

    def _seed_file(self, data: dict, reviewer, stats: dict):
        grade_cfg = data["grade"]
        subj_cfg = data["subject"]
        sem = self._resolve_semester(data["semester"])

        # Resolve Grade 9 SchoolClassTrack by semantic match first (never blindly trust hardcoded DB PKs)
        class_track = (
            SchoolClassTrack.objects.filter(
                level__name_ar=grade_cfg["level_name_ar"],
                track__name_ar=grade_cfg["track_name_ar"],
                is_deleted=False,
            ).first()
            or SchoolClassTrack.objects.filter(
                level__order=9,
                is_deleted=False,
            ).order_by("-is_default", "id").first()
            or SchoolClassTrack.objects.filter(
                level__name_ar__icontains="التاسع",
                is_deleted=False,
            ).order_by("-is_default", "id").first()
            or SchoolClassTrack.objects.filter(
                id=grade_cfg["class_track_id"],
                is_deleted=False,
            ).first()
        )
        if not class_track:
            raise ValueError(f"SchoolClassTrack not found for {grade_cfg}")

        subj_code = subj_cfg.get("subject_code") or None
        school_subject = (
            SchoolSubject.objects.filter(name_ar=subj_cfg["name_ar"], is_deleted=False).first()
            or (SchoolSubject.objects.filter(subject_code=subj_code, is_deleted=False).first() if subj_code else None)
        )
        if not school_subject:
            next_subj_order = get_next_order(SchoolSubject, "subject_order")
            school_subject = SchoolSubject.objects.create(
                name_ar=subj_cfg["name_ar"],
                name_en=subj_cfg.get("name_en", ""),
                subject_code=subj_code,
                subject_order=next_subj_order,
                is_ministerial=bool(subj_cfg.get("is_ministerial", False)),
                is_detailed=bool(subj_cfg.get("is_detailed", True)),
                is_active=True,
            )
        elif not school_subject.subject_code and subj_code:
            school_subject.subject_code = subj_code
            school_subject.save(update_fields=["subject_code"])

        class_subject = SchoolClassSubject._base_manager.filter(
            class_track=class_track, school_subject=school_subject
        ).first()
        if class_subject:
            if class_subject.is_deleted or not class_subject.is_active:
                class_subject.is_deleted = False
                class_subject.is_active = True
                class_subject.save(update_fields=["is_deleted", "is_active"])
        else:
            class_subject = SchoolClassSubject.objects.create(
                class_track=class_track,
                school_subject=school_subject,
                added_to_total=True,
                is_active=True,
            )

        for u_cfg in data.get("units", []):
            unit_order = int(u_cfg.get("order", 1))
            unit_name_en = (u_cfg.get("name_en") or "").strip() or None
            unit = SchoolUnit.objects.filter(
                class_subject=class_subject,
                semester=sem,
                name_ar=u_cfg["name_ar"],
                is_deleted=False,
            ).first()
            u_created = False
            if not unit:
                if SchoolUnit.objects.filter(
                    class_subject=class_subject,
                    semester=sem,
                    order=unit_order,
                    is_deleted=False,
                ).exists():
                    unit_order = get_next_order(
                        SchoolUnit,
                        "order",
                        scope={"class_subject_id": class_subject.id, "semester_id": sem.id},
                    )
                if unit_name_en and SchoolUnit.objects.filter(
                    class_subject=class_subject,
                    semester=sem,
                    name_en=unit_name_en,
                    is_deleted=False,
                ).exists():
                    unit_name_en = f"{unit_name_en} ({unit_order})"
                unit = SchoolUnit.objects.create(
                    class_subject=class_subject,
                    semester=sem,
                    name_ar=u_cfg["name_ar"],
                    school_subject=school_subject,
                    name_en=unit_name_en,
                    order=unit_order,
                    is_active=True,
                )
                u_created = True
            if u_created:
                stats["units_created"] += 1
            elif unit.school_subject_id != school_subject.id:
                unit.school_subject = school_subject
                unit.save(update_fields=["school_subject"])

            for l_cfg in u_cfg.get("lessons", []):
                desired_order = int(l_cfg.get("order", 1))
                lesson = SchoolLesson.objects.filter(
                    unit=unit,
                    name_ar=l_cfg["name_ar"],
                    is_deleted=False,
                ).first()
                l_created = False
                if not lesson:
                    if SchoolLesson.objects.filter(unit=unit, order=desired_order, is_deleted=False).exists():
                        desired_order = get_next_order(SchoolLesson, "order", scope={"unit_id": unit.id})
                    lesson = SchoolLesson.objects.create(
                        unit=unit,
                        name_ar=l_cfg["name_ar"],
                        school_subject=school_subject,
                        name_en=l_cfg.get("name_en", ""),
                        order=desired_order,
                        is_active=True,
                    )
                    l_created = True
                if l_created:
                    stats["lessons_created"] += 1

                if l_cfg.get("outcome"):
                    lo_code = f"{subj_cfg.get('subject_code') or 'SUB'}-U{u_cfg['order']}-L{l_cfg['order']}"
                    _, lo_created = SchoolLearningOutcome.objects.get_or_create(
                        lesson=lesson,
                        description=l_cfg["outcome"],
                        defaults={
                            "unit": unit,
                            "school_subject": school_subject,
                            "scope_type": "lesson",
                            "target_group": l_cfg.get("target_group", "both"),
                            "is_suitable_for_deaf_mute": bool(l_cfg.get("is_suitable_for_deaf_mute", True)),
                            "code": lo_code[:50],
                            "order": int(l_cfg.get("order", 1)),
                            "is_active": True,
                        },
                    )
                    if lo_created:
                        stats["outcomes_created"] += 1

                for q_cfg in l_cfg.get("questions", []):
                    self._seed_question(q_cfg, lesson=lesson, sem=sem, reviewer=reviewer, stats=stats)

    def _seed_question(self, q_cfg: dict, lesson: SchoolLesson, sem: UniversitySemester, reviewer, stats: dict) -> Question:
        existing = Question.objects.filter(
            school_lesson=lesson,
            content=q_cfg["content"],
            is_deleted=False,
        ).first()
        if existing:
            stats["questions_existing"] += 1
            return existing

        q = Question.objects.create(
            content=q_cfg["content"],
            description=q_cfg.get("description") or "",
            school_lesson=lesson,
            semester=sem,
            institution_type="school",
            source_origin=Question.SourceOriginChoices.BANK,
            questionType=q_cfg["questionType"],
            bloomLevel=q_cfg.get("bloomLevel", Question.BloomChoices.REMEMBER),
            difficulty=int(q_cfg.get("difficulty", 1)),
            defaultMark=float(q_cfg.get("defaultMark", 1.0)),
            expected_time_minutes=int(q_cfg.get("expected_time_minutes", 1)),
            is_suitable_for_deaf_mute=bool(q_cfg.get("is_suitable_for_deaf_mute", True)),
            isTrue=q_cfg.get("isTrue"),
            answerText=q_cfg.get("answerText") or "",
            status=Question.StatusChoices.APPROVED,
            createdBy=reviewer,
            reviewer=reviewer,
            approved_at=timezone.now(),
        )
        stats["questions_created"] += 1

        for idx, opt in enumerate(q_cfg.get("options") or [], start=1):
            Answer.objects.create(
                question=q,
                text=opt["text"],
                isTrue=bool(opt.get("isTrue", False)),
                order_index=idx,
            )
            stats["answers_created"] += 1

        for mp in q_cfg.get("matching_pairs") or []:
            MatchingPair.objects.create(
                question=q,
                left_text=mp["left_text"],
                right_text=mp["right_text"],
                order=int(mp.get("order", 1)),
            )
            stats["advanced_created"] += 1

        for oi in q_cfg.get("ordering_items") or []:
            OrderingItem.objects.create(
                question=q,
                text=oi["text"],
                correct_position=int(oi["correct_position"]),
            )
            stats["advanced_created"] += 1

        for ba in q_cfg.get("blank_answers") or []:
            BlankAnswer.objects.create(
                question=q,
                blank_index=int(ba.get("blank_index", 1)),
                accepted_answers=list(ba.get("accepted_answers") or []),
                is_case_sensitive=bool(ba.get("is_case_sensitive", False)),
            )
            stats["advanced_created"] += 1

        for sub_cfg in q_cfg.get("sub_questions") or []:
            sub_q = self._seed_question(sub_cfg, lesson=lesson, sem=sem, reviewer=reviewer, stats=stats)
            CaseStudySubQuestion.objects.create(
                parent_question=q,
                sub_question=sub_q,
                order=int(sub_cfg.get("order", 1)),
                sub_mark=float(sub_cfg.get("sub_mark", 1.0)),
            )
            stats["advanced_created"] += 1

        return q
