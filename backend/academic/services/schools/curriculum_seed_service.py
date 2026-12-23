"""Idempotent curriculum seeder (levels, tracks, subjects, units, lessons, outcomes)."""
from __future__ import annotations

from typing import Any, Dict, Iterable

from academic.choices.school_choices import ClassPhaseChoice, ClassTypeChoice
from academic.models import (
    SchoolClassSubject,
    SchoolClassTrack,
    SchoolLearningOutcome,
    SchoolLesson,
    SchoolLevel,
    SchoolSubject,
    SchoolTrack,
    SchoolUnit,
)


def _upsert_safe(model, lookups: Iterable[dict], defaults: dict):
    """Find an active record matching any unique lookup candidate, or create a new one."""
    qs = model.objects.filter(is_deleted=False)
    for lk in lookups:
        obj = qs.filter(**lk).first()
        if obj is not None:
            changed = False
            for k, v in defaults.items():
                if getattr(obj, k) is None and v is not None:
                    setattr(obj, k, v)
                    changed = True
            if changed:
                obj.save()
            return obj
    create_data = dict(defaults)
    for lk in lookups:
        for k, v in lk.items():
            create_data.setdefault(k, v)
    return model.objects.create(**create_data)


def seed_school_curriculum(semesters: dict, marks_systems: dict) -> Dict[str, Any]:
    """Seed school levels, tracks, class-tracks, subjects, class-subjects, units, lessons & outcomes."""
    levels = {}
    for code, ar, en, stage, order, is_min in [
        ('G09', 'الصف التاسع الأساسي', 'Grade 9 Basic', ClassPhaseChoice.PREPARATORY, 9, True),
        ('G10', 'الصف الأول الثانوي', 'Grade 10 Secondary', ClassPhaseChoice.SECONDARY, 10, False),
        ('G11', 'الصف الثاني الثانوي', 'Grade 11 Secondary', ClassPhaseChoice.SECONDARY, 11, False),
        ('G12', 'الصف الثالث الثانوي', 'Grade 12 Secondary', ClassPhaseChoice.SECONDARY, 12, True),
    ]:
        levels[code] = _upsert_safe(
            SchoolLevel,
            [{'code': code}, {'order': order}, {'name_ar': ar}],
            {
                'code': code, 'name_ar': ar, 'name_en': en, 'stage': stage,
                'level_type': ClassTypeChoice.REGULAR, 'ministerial': is_min,
                'order': order, 'is_active': True, 'is_deleted': False,
            },
        )

    tracks = {}
    for code, ar, en in [
        ('GEN', 'المسار العام', 'General'),
        ('SCI', 'المسار العلمي', 'Scientific'),
        ('LIT', 'المسار الأدبي', 'Literary'),
    ]:
        tracks[code] = _upsert_safe(
            SchoolTrack,
            [{'code': code}, {'name_ar': ar}, {'name_en': en}],
            {'code': code, 'name_ar': ar, 'name_en': en, 'is_active': True, 'is_deleted': False},
        )

    class_tracks = {}
    for key, lvl_code, trk_code, is_def in [
        ('G09_GEN', 'G09', 'GEN', True),
        ('G10_GEN', 'G10', 'GEN', True),
        ('G11_SCI', 'G11', 'SCI', True),
        ('G11_LIT', 'G11', 'LIT', False),
        ('G12_SCI', 'G12', 'SCI', True),
        ('G12_LIT', 'G12', 'LIT', False),
    ]:
        existing = SchoolClassTrack.objects.filter(
            level=levels[lvl_code], track=tracks[trk_code], is_deleted=False
        ).first()
        if existing:
            class_tracks[key] = existing
        else:
            has_def = SchoolClassTrack.objects.filter(
                level=levels[lvl_code], is_default=True, is_deleted=False
            ).exists()
            class_tracks[key] = SchoolClassTrack.objects.create(
                level=levels[lvl_code],
                track=tracks[trk_code],
                is_default=is_def and not has_def,
                is_active=True,
                is_deleted=False,
            )

    subjects = {}
    for order, code, ar, en, is_min in [
        (1, 'QUR', 'القرآن الكريم وعلومه', 'Holy Quran', True),
        (2, 'ISL', 'التربية الإسلامية', 'Islamic Education', True),
        (3, 'ARB', 'اللغة العربية', 'Arabic Language', True),
        (4, 'ENG', 'اللغة الإنجليزية', 'English Language', True),
        (5, 'MTH', 'الرياضيات', 'Mathematics', True),
        (6, 'SCI', 'العلوم العامة', 'General Science', True),
        (7, 'SOC', 'الاجتماعيات', 'Social Studies', True),
        (8, 'PHY', 'الفيزياء', 'Physics', True),
        (9, 'CHM', 'الكيمياء', 'Chemistry', True),
        (10, 'BIO', 'الأحياء', 'Biology', True),
        (11, 'HIS', 'التاريخ', 'History', True),
        (12, 'GEO', 'الجغرافيا', 'Geography', True),
    ]:
        subjects[code] = _upsert_safe(
            SchoolSubject,
            [{'subject_code': code}, {'name_ar': ar}, {'subject_order': order}],
            {
                'subject_code': code, 'name_ar': ar, 'name_en': en, 'subject_order': order,
                'is_ministerial': is_min, 'is_detailed': True,
                'is_active': True, 'is_deleted': False,
            },
        )

    ct_subject_map = {
        'G09_GEN': ['QUR', 'ISL', 'ARB', 'ENG', 'MTH', 'SCI', 'SOC'],
        'G10_GEN': ['QUR', 'ISL', 'ARB', 'ENG', 'MTH', 'PHY', 'CHM', 'BIO'],
        'G11_SCI': ['QUR', 'ISL', 'ARB', 'ENG', 'MTH', 'PHY', 'CHM', 'BIO'],
        'G11_LIT': ['QUR', 'ISL', 'ARB', 'ENG', 'HIS', 'GEO'],
        'G12_SCI': ['QUR', 'ISL', 'ARB', 'ENG', 'MTH', 'PHY', 'CHM', 'BIO'],
        'G12_LIT': ['QUR', 'ISL', 'ARB', 'ENG', 'HIS', 'GEO'],
    }
    sys_30_70 = marks_systems['SYS_100_30_70']
    sys_20_80 = marks_systems['SYS_100_20_80']
    class_subjects = {}
    for ct_key, sub_codes in ct_subject_map.items():
        ms = sys_20_80 if ct_key.startswith('G12') else sys_30_70
        for sc in sub_codes:
            cs, _ = SchoolClassSubject.objects.update_or_create(
                class_track=class_tracks[ct_key],
                school_subject=subjects[sc],
                is_deleted=False,
                defaults={
                    'marks_system': ms, 'min_score': 50, 'max_score': 100,
                    'added_to_total': True, 'optional': False,
                    'is_core_subject': sc in ('ARB', 'MTH', 'QUR'),
                    'priority_weight': 2 if sc in ('MTH', 'ARB') else 1,
                    'is_active': True,
                },
            )
            class_subjects[(ct_key, sc)] = cs

    units_count = lessons_count = outcomes_count = 0
    for ct_key in ('G09_GEN', 'G12_SCI', 'G12_LIT'):
        for sc in ct_subject_map[ct_key]:
            cs = class_subjects[(ct_key, sc)]
            subj = subjects[sc]
            for sem_order in (1, 2):
                sem = semesters[sem_order]
                for u_ord in (1, 2):
                    unit, _ = SchoolUnit.objects.update_or_create(
                        class_subject=cs,
                        semester=sem,
                        order=u_ord,
                        is_deleted=False,
                        defaults={
                            'school_subject': subj,
                            'name_ar': f"الوحدة {u_ord} — {subj.name_ar} (ف{sem_order})",
                            'name_en': f"Unit {u_ord} - {subj.name_en} (S{sem_order})",
                            'is_active': True,
                        },
                    )
                    units_count += 1
                    for l_ord in (1, 2):
                        lesson, _ = SchoolLesson.objects.update_or_create(
                            unit=unit,
                            order=l_ord,
                            is_deleted=False,
                            defaults={
                                'school_subject': subj,
                                'name_ar': f"الدرس {l_ord}: مفاهيم وتطبيقات {subj.name_ar}",
                                'name_en': f"Lesson {l_ord}: {subj.name_en}",
                                'is_active': True,
                            },
                        )
                        lessons_count += 1
                        SchoolLearningOutcome.objects.update_or_create(
                            unit=unit,
                            lesson=lesson,
                            order=1,
                            is_deleted=False,
                            defaults={
                                'school_subject': subj,
                                'code': f"{ct_key}-{sc}-S{sem_order}U{u_ord}L{l_ord}",
                                'description': f"أن يتقن الطالب المهارات الأساسية في {lesson.name_ar}.",
                                'is_active': True,
                            },
                        )
                        outcomes_count += 1

    return {
        'levels': levels, 'tracks': tracks, 'class_tracks': class_tracks,
        'subjects': subjects, 'class_subjects': class_subjects,
        'units_count': units_count, 'lessons_count': lessons_count, 'outcomes_count': outcomes_count,
    }
