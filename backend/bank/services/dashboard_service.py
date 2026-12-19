"""
Comprehensive Dashboard Analytics Service.
Provides 100% live database metrics for both the classic Dashboard sections
and the new enterprise charts:
- National Geographic Exam Centers (Governorates)
- Sovereign Readiness Radial Rings (SHA-256 Keys, Approved Exams, Seating, Bank Approval)
- Top 10 Exam Centers Secret Print Load (Student Sheets + Reserve Sheets + Envelopes)
- Curriculum Architecture Coverage (Units & Lessons per Subject)
- OMR / AI Scanning Batches Breakdown & Student Academic Tracks
- Active Exams & Secret Print Envelope Lifecycle
- Multi-Institution Question Bank, Bloom, Difficulty, Types, Audit Logs & Top Contributors
"""

from __future__ import annotations

import html
import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone

from academic.models import (
    AcademicYear,
    ExamCenter,
    ExamCommittee,
    LearningOutcome,
    SchoolLearningOutcome,
    SchoolLesson,
    SchoolSubject,
    SchoolUnit,
    Student,
    StudentEnrollment,
    UniversityLesson,
    UniversitySubject,
    UniversityUnit,
)
from academic.models.institutes import (
    InstituteLesson,
    InstituteSubject,
    InstituteUnit,
)
from bank.models.AcademicMediaAsset import AcademicMediaAsset
from bank.models.ApprovalWorkflow import (
    QuestionApprovalAction,
    QuestionApprovalStage,
    QuestionApprovalWorkflow,
)
from bank.models.AuditLog import AuditLog
from bank.models.Question import Question
from bank.utils.bloom import BLOOM_DEFINITIONS, normalize_bloom_level
from exams.models.Exam import Exam
from exams.models.ExamDistribution import ExamDistribution
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from exams.models.ExamQuestionOrder import ExamQuestionOrder
from exams.models.ExamVersion import ExamVersion
from exams.models.StudentExamRegistration import StudentExamRegistration
from submissions.models.Submission import Submission
from submissions.models.SubmissionBatch import SubmissionBatch


VALID_PERIODS = ("week", "month", "year", "all")
VALID_INSTITUTIONS = ("all", "school", "university", "institute")

QUESTION_TYPE_LABELS = {
    "Single Choice": "اختيار واحد",
    "Multiple Choice": "اختيار من متعدد",
    "True/False": "صح وخطأ",
    "Essay": "مقالي",
    "Fill in the Blanks": "إكمال الفراغ",
    "Matching": "مطابقة",
    "Ordering": "ترتيب",
    "Case Study": "دراسة حالة",
    "mcq": "اختيار واحد",
    "true_false": "صح وخطأ",
    "essay": "مقالي",
}

DIFFICULTY_META = (
    {"key": 1, "name": "سهل", "color": "#0d9488"},
    {"key": 2, "name": "متوسط", "color": "#0174c8"},
    {"key": 3, "name": "صعب", "color": "#d97706"},
)

AUDIT_COLOR_MAP = {
    "اعتماد": "teal",
    "إنشاء": "primary",
    "استيراد جماعي": "primary",
    "تقديم للمراجعة": "brand-mid",
    "تعديل": "slate",
    "طباعة": "brand-deep",
    "مزامنة": "teal",
    "إرجاع للمرحلة السابقة": "amber",
    "إلغاء اعتماد": "amber",
    "رفض": "amber",
    "حذف": "slate",
}

OMR_BATCH_STATUS_META = (
    {"key": "completed", "label": "مكتمل بنجاح", "color": "#0d9488"},
    {"key": "partially_completed", "label": "مكتمل جزئياً", "color": "#0174c8"},
    {"key": "processing", "label": "قيد المعالجة", "color": "#38bdf8"},
    {"key": "pending", "label": "في الانتظار", "color": "#94a3b8"},
    {"key": "failed", "label": "فشل / إعادة مسح", "color": "#f59e0b"},
)


def _strip_html(raw: Optional[str]) -> str:
    if not raw:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", str(raw))
    cleaned = html.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _format_user_name(user_obj: Any) -> str:
    if not user_obj:
        return "النظام الآلي"
    first = getattr(user_obj, "first_name", "") or ""
    last = getattr(user_obj, "last_name", "") or ""
    full = f"{first} {last}".strip()
    if full:
        return full
    return getattr(user_obj, "username", "") or f"مستخدم #{getattr(user_obj, 'id', '')}"


def _resolve_period_start(now: datetime, period: str) -> Optional[datetime]:
    if period == "week":
        return now - timedelta(days=7)
    if period == "month":
        return now - timedelta(days=30)
    if period == "year":
        return now - timedelta(days=365)
    return None


def _compute_type_distribution(qs, total: int) -> List[Dict[str, Any]]:
    raw_rows = qs.values("questionType").annotate(count=Count("id"))
    agg: Dict[str, int] = {}
    for row in raw_rows:
        raw_t = row["questionType"]
        label = QUESTION_TYPE_LABELS.get(raw_t, raw_t or "أخرى")
        agg[label] = agg.get(label, 0) + row["count"]

    palette = ["#0174c8", "#0d9488", "#d97706", "#37adf9", "#64748b", "#94a3b8"]
    sorted_items = sorted(agg.items(), key=lambda item: item[1], reverse=True)
    result: List[Dict[str, Any]] = []
    for idx, (label, cnt) in enumerate(sorted_items):
        pct = round((cnt / total) * 100.0, 1) if total > 0 else 0.0
        result.append(
            {
                "type": label,
                "name": label,
                "count": cnt,
                "percentage": pct,
                "color": palette[idx % len(palette)],
            }
        )
    return result


def _compute_difficulty_distribution(qs, total: int) -> List[Dict[str, Any]]:
    diff_map = {
        row["difficulty"]: row["count"]
        for row in qs.values("difficulty").annotate(count=Count("id"))
    }
    result: List[Dict[str, Any]] = []
    for cfg in DIFFICULTY_META:
        cnt = diff_map.get(cfg["key"], 0)
        pct = round((cnt / total) * 100.0, 1) if total > 0 else 0.0
        result.append(
            {
                "key": cfg["key"],
                "name": cfg["name"],
                "color": cfg["color"],
                "count": cnt,
                "percentage": pct,
            }
        )
    return result


def _compute_bloom_distribution(qs, total: int) -> List[Dict[str, Any]]:
    raw_rows = qs.values("bloomLevel").annotate(count=Count("id"))
    normalized_counts: Dict[str, int] = {d["key"]: 0 for d in BLOOM_DEFINITIONS}
    for row in raw_rows:
        norm_key = normalize_bloom_level(row["bloomLevel"], default="تذكر")
        if norm_key in normalized_counts:
            normalized_counts[norm_key] += row["count"]

    bloom_colors = {
        "تذكر": "#37adf9",
        "فهم": "#0174c8",
        "تطبيق": "#0d9488",
        "تحليل": "#14b8a6",
        "تقييم": "#d97706",
        "ابتكار": "#064f86",
    }
    items: List[Dict[str, Any]] = []
    for d in BLOOM_DEFINITIONS:
        key = d["key"]
        cnt = normalized_counts.get(key, 0)
        pct = round((cnt / total) * 100.0, 1) if total > 0 else 0.0
        items.append(
            {
                "name": key,
                "color": bloom_colors.get(key, d["color"]),
                "count": cnt,
                "percentage": pct,
            }
        )
    return items


def _resolve_question_subject_and_lesson(q: Question) -> Tuple[str, str]:
    try:
        if q.school_lesson_id and q.school_lesson:
            sl = q.school_lesson
            lesson_name = sl.name_ar or sl.name_en or "درس مدرسي"
            subj_name = "مادة مدرسية"
            if sl.school_subject_id and sl.school_subject:
                subj_name = sl.school_subject.name_ar or sl.school_subject.name_en or subj_name
            elif sl.unit_id and sl.unit:
                if sl.unit.school_subject_id and sl.unit.school_subject:
                    subj_name = sl.unit.school_subject.name_ar or sl.unit.school_subject.name_en or subj_name
                elif sl.unit.class_subject_id and sl.unit.class_subject and sl.unit.class_subject.school_subject:
                    ss = sl.unit.class_subject.school_subject
                    subj_name = ss.name_ar or ss.name_en or subj_name
            return subj_name, lesson_name

        if q.institute_lesson_id and q.institute_lesson:
            il = q.institute_lesson
            lesson_name = il.name_ar or il.name_en or "وحدة تدريبية"
            subj_name = "مادة تدريبية"
            if il.subject_id and il.subject:
                subj_name = il.subject.name_ar or il.subject.name_en or subj_name
            elif il.unit_id and il.unit and il.unit.subject:
                subj_name = il.unit.subject.name_ar or il.unit.subject.name_en or subj_name
            return subj_name, lesson_name

        if q.lesson_id and q.lesson:
            ul = q.lesson
            lesson_name = ul.name_ar or ul.name_en or "محاضرة جامعية"
            subj_name = "مقرر جامعي"
            if getattr(ul, "subject_id", None) and getattr(ul, "subject", None):
                subj_name = ul.subject.name_ar or ul.subject.name_en or subj_name
            elif getattr(ul, "unit_id", None) and getattr(ul, "unit", None):
                ss = getattr(ul.unit, "semester_subject", None)
                if ss:
                    if getattr(ss, "fk_subject", None):
                        subj_name = ss.fk_subject.name_ar or ss.fk_subject.name_en or subj_name
                    elif getattr(ss, "course", None):
                        subj_name = ss.course.name_ar or ss.course.name_en or subj_name
            return subj_name, lesson_name
    except Exception:
        pass

    if q.source_origin == Question.SourceOriginChoices.IMPORTED_MODEL:
        return "نموذج اختبار جاهز", "حزمة وزارية معزولة"
    return "عام", "عام"


def _build_subject_analytics(bank_qs, exams_qs, institution_type: str) -> List[Dict[str, Any]]:
    subjects_acc: Dict[str, Dict[str, Any]] = {}

    def _upsert(key: str, name: str, approved_inc: int = 0, pending_inc: int = 0, ready_inc: int = 0):
        if not name:
            return
        entry = subjects_acc.get(key)
        if not entry:
            entry = {
                "id": key,
                "name": name,
                "bank_approved": 0,
                "bank_pending": 0,
                "ready_models_count": 0,
                "count": 0,
            }
            subjects_acc[key] = entry
        entry["bank_approved"] += approved_inc
        entry["bank_pending"] += pending_inc
        entry["ready_models_count"] += ready_inc
        entry["count"] = entry["bank_approved"] + entry["bank_pending"] + entry["ready_models_count"]

    if institution_type in ("all", "school"):
        school_rows = (
            bank_qs.filter(school_lesson__isnull=False)
            .values(
                "status",
                "school_lesson__school_subject__id",
                "school_lesson__school_subject__name_ar",
                "school_lesson__unit__school_subject__id",
                "school_lesson__unit__school_subject__name_ar",
                "school_lesson__unit__class_subject__school_subject__id",
                "school_lesson__unit__class_subject__school_subject__name_ar",
            )
            .annotate(cnt=Count("id"))
        )
        for r in school_rows:
            sid = (
                r["school_lesson__school_subject__id"]
                or r["school_lesson__unit__school_subject__id"]
                or r["school_lesson__unit__class_subject__school_subject__id"]
            )
            sname = (
                r["school_lesson__school_subject__name_ar"]
                or r["school_lesson__unit__school_subject__name_ar"]
                or r["school_lesson__unit__class_subject__school_subject__name_ar"]
                or "مادة مدرسية"
            )
            is_app = r["status"] == Question.StatusChoices.APPROVED
            _upsert(f"sch_{sid or sname}", sname, approved_inc=r["cnt"] if is_app else 0, pending_inc=0 if is_app else r["cnt"])

    if institution_type in ("all", "university"):
        uni_rows = (
            bank_qs.filter(lesson__isnull=False)
            .values(
                "status",
                "lesson__subject__id",
                "lesson__subject__name_ar",
                "lesson__unit__semester_subject__fk_subject__id",
                "lesson__unit__semester_subject__fk_subject__name_ar",
                "lesson__unit__semester_subject__course__id",
                "lesson__unit__semester_subject__course__name_ar",
            )
            .annotate(cnt=Count("id"))
        )
        for r in uni_rows:
            sid = (
                r["lesson__subject__id"]
                or r["lesson__unit__semester_subject__fk_subject__id"]
                or r["lesson__unit__semester_subject__course__id"]
            )
            sname = (
                r["lesson__subject__name_ar"]
                or r["lesson__unit__semester_subject__fk_subject__name_ar"]
                or r["lesson__unit__semester_subject__course__name_ar"]
                or "مقرر جامعي"
            )
            is_app = r["status"] == Question.StatusChoices.APPROVED
            _upsert(f"uni_{sid or sname}", sname, approved_inc=r["cnt"] if is_app else 0, pending_inc=0 if is_app else r["cnt"])

    if institution_type in ("all", "institute"):
        inst_rows = (
            bank_qs.filter(institute_lesson__isnull=False)
            .values(
                "status",
                "institute_lesson__subject__id",
                "institute_lesson__subject__name_ar",
                "institute_lesson__unit__subject__id",
                "institute_lesson__unit__subject__name_ar",
            )
            .annotate(cnt=Count("id"))
        )
        for r in inst_rows:
            sid = r["institute_lesson__subject__id"] or r["institute_lesson__unit__subject__id"]
            sname = r["institute_lesson__subject__name_ar"] or r["institute_lesson__unit__subject__name_ar"] or "مادة تدريبية"
            is_app = r["status"] == Question.StatusChoices.APPROVED
            _upsert(f"inst_{sid or sname}", sname, approved_inc=r["cnt"] if is_app else 0, pending_inc=0 if is_app else r["cnt"])

    ready_order_rows = (
        ExamQuestionOrder.objects.filter(
            is_deleted=False,
            examVersion__is_deleted=False,
            examVersion__exam__in=exams_qs,
            question__is_deleted=False,
            question__source_origin=Question.SourceOriginChoices.IMPORTED_MODEL,
        )
        .values(
            "examVersion__exam__id",
            "examVersion__exam__title",
            "examVersion__exam__school_subject__id",
            "examVersion__exam__school_subject__name_ar",
            "examVersion__exam__class_subject__school_subject__id",
            "examVersion__exam__class_subject__school_subject__name_ar",
            "examVersion__exam__subject__id",
            "examVersion__exam__subject__name_ar",
        )
        .annotate(distinct_questions=Count("question_id", distinct=True))
    )
    for r in ready_order_rows:
        sch_id = r["examVersion__exam__school_subject__id"] or r["examVersion__exam__class_subject__school_subject__id"]
        sch_name = r["examVersion__exam__school_subject__name_ar"] or r["examVersion__exam__class_subject__school_subject__name_ar"]
        uni_id = r["examVersion__exam__subject__id"]
        uni_name = r["examVersion__exam__subject__name_ar"]
        if sch_id or sch_name:
            _upsert(f"sch_{sch_id or sch_name}", sch_name or r["examVersion__exam__title"], ready_inc=r["distinct_questions"])
        elif uni_id or uni_name:
            _upsert(f"uni_{uni_id or uni_name}", uni_name or r["examVersion__exam__title"], ready_inc=r["distinct_questions"])
        else:
            title_clean = (r["examVersion__exam__title"] or "اختبار معتمد").replace("اختبار ", "").strip()
            _upsert(f"exam_{r['examVersion__exam__id']}", title_clean or "مادة اختبار", ready_inc=r["distinct_questions"])

    sorted_subjects = sorted(subjects_acc.values(), key=lambda x: x["count"], reverse=True)[:8]

    # Pad up to 6 subjects with active SchoolSubjects for visual balance in the bar chart
    if len(sorted_subjects) < 6 and institution_type in ("all", "school"):
        existing_names = {s["name"] for s in sorted_subjects}
        for s in SchoolSubject.objects.filter(is_deleted=False).order_by("id")[:10]:
            sname = s.name_ar or s.name_en
            if sname and sname not in existing_names:
                sorted_subjects.append(
                    {
                        "id": f"sch_{s.id}",
                        "name": sname,
                        "bank_approved": 0,
                        "bank_pending": 0,
                        "ready_models_count": 0,
                        "count": 0,
                    }
                )
                existing_names.add(sname)
            if len(sorted_subjects) >= 6:
                break

    return sorted_subjects


def _build_geographic_centers(institution_type: str = "all") -> Dict[str, Any]:
    if institution_type in ("university", "institute"):
        return {
            "governorates_count": 0,
            "total_centers": 0,
            "items": [],
        }
    rows = list(
        ExamCenter.objects.filter(is_deleted=False, governorate__isnull=False)
        .values("governorate__id", "governorate__name_ar")
        .annotate(centers_count=Count("id"))
        .order_by("-centers_count")
    )
    total_centers = ExamCenter.objects.filter(is_deleted=False).count()
    items: List[Dict[str, Any]] = []
    for r in rows:
        cnt = r["centers_count"] or 0
        items.append(
            {
                "id": r["governorate__id"],
                "name": r["governorate__name_ar"] or "غير محدد",
                "centers_count": cnt,
                "percentage": round((cnt / total_centers) * 100.0, 1) if total_centers > 0 else 0.0,
            }
        )
    return {
        "governorates_count": len(items),
        "total_centers": total_centers,
        "items": items,
    }


def _build_print_load_analytics(envelopes_qs) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Aggregates secret print load at two levels so large-scale deployments (hundreds of centers)
    never overcrowd the chart:
      1. By Governorate (100% total sheets & envelopes coverage) with per-governorate top 10 centers.
      2. Top 10 heaviest centers overall across all governorates.
    """
    center_rows = list(
        envelopes_qs.values(
            "governorate__id",
            "governorate__name_ar",
            "exam_center__governorate__id",
            "exam_center__governorate__name_ar",
            "exam_center__id",
            "exam_center__name_ar",
            "organization__id",
            "organization__name_ar",
        )
        .annotate(
            envelopes_count=Count("id"),
            students_sheets=Sum("students_count"),
            reserve_sheets=Sum("reserve_count"),
            total_sheets=Sum("total_sheets"),
            sealed_count=Count(
                "id",
                filter=Q(
                    status__in=[
                        ExamPrintEnvelope.Status.VERIFIED_SEALED,
                        ExamPrintEnvelope.Status.DISPATCHED,
                    ]
                ),
            ),
        )
        .order_by("-total_sheets")
    )

    gov_acc: Dict[str, Dict[str, Any]] = {}
    centers_acc: Dict[str, Dict[str, Any]] = {}

    for r in center_rows:
        gov_id = r["governorate__id"] or r["exam_center__governorate__id"]
        gov_name = r["governorate__name_ar"] or r["exam_center__governorate__name_ar"] or "جهات مركزية / غير مصنف"
        gov_key = f"gov_{gov_id}" if gov_id is not None else "gov_unassigned"

        raw_center_name = r["exam_center__name_ar"] or r["organization__name_ar"] or "مركز عام"
        center_key = (
            f"ec_{r['exam_center__id']}"
            if r["exam_center__id"] is not None
            else f"org_{r['organization__id'] or raw_center_name}"
        )

        env_cnt = r["envelopes_count"] or 0
        stu_sh = r["students_sheets"] or 0
        res_sh = r["reserve_sheets"] or 0
        tot_sh = r["total_sheets"] or 0
        seal_cnt = r["sealed_count"] or 0

        # Merge center entry
        c_entry = centers_acc.get(center_key)
        if not c_entry:
            c_entry = {
                "id": center_key,
                "name": raw_center_name,
                "short_name": raw_center_name[:26] + ("…" if len(raw_center_name) > 26 else ""),
                "governorate_key": gov_key,
                "governorate_name": gov_name,
                "envelopes_count": 0,
                "students_sheets": 0,
                "reserve_sheets": 0,
                "total_sheets": 0,
                "sealed_count": 0,
            }
            centers_acc[center_key] = c_entry
        c_entry["envelopes_count"] += env_cnt
        c_entry["students_sheets"] += stu_sh
        c_entry["reserve_sheets"] += res_sh
        c_entry["total_sheets"] += tot_sh
        c_entry["sealed_count"] += seal_cnt

        # Merge governorate entry
        g_entry = gov_acc.get(gov_key)
        if not g_entry:
            g_entry = {
                "key": gov_key,
                "name": gov_name,
                "centers_keys": set(),
                "envelopes_count": 0,
                "students_sheets": 0,
                "reserve_sheets": 0,
                "total_sheets": 0,
                "sealed_count": 0,
            }
            gov_acc[gov_key] = g_entry
        g_entry["centers_keys"].add(center_key)
        g_entry["envelopes_count"] += env_cnt
        g_entry["students_sheets"] += stu_sh
        g_entry["reserve_sheets"] += res_sh
        g_entry["total_sheets"] += tot_sh
        g_entry["sealed_count"] += seal_cnt

    all_centers_sorted = sorted(centers_acc.values(), key=lambda x: x["total_sheets"], reverse=True)
    top_10_centers = all_centers_sorted[:10]

    by_governorate: List[Dict[str, Any]] = []
    for g in sorted(gov_acc.values(), key=lambda x: x["total_sheets"], reverse=True):
        gov_centers = [c for c in all_centers_sorted if c["governorate_key"] == g["key"]][:10]
        by_governorate.append(
            {
                "key": g["key"],
                "name": g["name"],
                "centers_count": len(g["centers_keys"]),
                "envelopes_count": g["envelopes_count"],
                "students_sheets": g["students_sheets"],
                "reserve_sheets": g["reserve_sheets"],
                "total_sheets": g["total_sheets"],
                "sealed_count": g["sealed_count"],
                "top_centers": gov_centers,
            }
        )

    return by_governorate, top_10_centers


def _build_curriculum_coverage(institution_type: str) -> Dict[str, Any]:
    items: List[Dict[str, Any]] = []

    if institution_type in ("all", "school"):
        rows = (
            SchoolUnit.objects.filter(is_deleted=False, school_subject__isnull=False)
            .values("school_subject__id", "school_subject__name_ar")
            .annotate(
                units_count=Count("id", distinct=True),
                lessons_count=Count("school_lessons", filter=Q(school_lessons__is_deleted=False), distinct=True),
            )
            .order_by("-lessons_count", "-units_count")[:10]
        )
        for r in rows:
            items.append(
                {
                    "id": f"sch_{r['school_subject__id']}",
                    "name": r["school_subject__name_ar"] or "مادة",
                    "units_count": r["units_count"] or 0,
                    "lessons_count": r["lessons_count"] or 0,
                }
            )

    if institution_type in ("all", "university"):
        rows = (
            UniversityUnit.objects.filter(is_deleted=False, semester_subject__fk_subject__isnull=False)
            .values("semester_subject__fk_subject__id", "semester_subject__fk_subject__name_ar")
            .annotate(
                units_count=Count("id", distinct=True),
                lessons_count=Count("university_lessons", filter=Q(university_lessons__is_deleted=False), distinct=True),
            )
            .order_by("-lessons_count", "-units_count")[:10]
        )
        for r in rows:
            items.append(
                {
                    "id": f"uni_{r['semester_subject__fk_subject__id']}",
                    "name": r["semester_subject__fk_subject__name_ar"] or "مقرر",
                    "units_count": r["units_count"] or 0,
                    "lessons_count": r["lessons_count"] or 0,
                }
            )

    if institution_type in ("all", "institute"):
        rows = (
            InstituteUnit.objects.filter(is_deleted=False, subject__isnull=False)
            .values("subject__id", "subject__name_ar")
            .annotate(
                units_count=Count("id", distinct=True),
                lessons_count=Count("institute_lessons", filter=Q(institute_lessons__is_deleted=False), distinct=True),
            )
            .order_by("-lessons_count", "-units_count")[:10]
        )
        for r in rows:
            items.append(
                {
                    "id": f"inst_{r['subject__id']}",
                    "name": r["subject__name_ar"] or "مادة تدريبية",
                    "units_count": r["units_count"] or 0,
                    "lessons_count": r["lessons_count"] or 0,
                }
            )

    items = sorted(items, key=lambda x: (x["lessons_count"], x["units_count"]), reverse=True)[:10]

    return {
        "total_units": sum(i["units_count"] for i in items),
        "total_lessons": sum(i["lessons_count"] for i in items),
        "subjects_covered": len(items),
        "items": items,
    }


def _scope_students_qs(institution_type: str):
    qs = Student.objects.filter(is_deleted=False)
    if institution_type == "university":
        return qs.filter(
            Q(university_college__isnull=False)
            | Q(university_department__isnull=False)
            | Q(university_specialization__isnull=False)
            | Q(university_level__isnull=False)
        )
    if institution_type == "institute":
        return qs.filter(
            Q(institute_field__isnull=False)
            | Q(institute_education_system__isnull=False)
            | Q(institute_specialization__isnull=False)
            | Q(institute_level__isnull=False)
        )
    if institution_type == "school":
        return qs.filter(
            Q(class_track__isnull=False)
            | Q(exam_center__isnull=False)
            | Q(
                university_college__isnull=True,
                university_department__isnull=True,
                university_specialization__isnull=True,
                institute_field__isnull=True,
                institute_specialization__isnull=True,
            )
        )
    return qs


def _build_student_tracks(institution_type: str = "all") -> List[Dict[str, Any]]:
    palette = ["#0174c8", "#0d9488", "#d97706", "#37adf9", "#64748b"]
    result: List[Dict[str, Any]] = []

    if institution_type in ("all", "school"):
        rows = list(
            StudentEnrollment.objects.filter(is_deleted=False, class_track__isnull=False)
            .values("class_track__level__name_ar", "class_track__track__name_ar")
            .annotate(count=Count("id"))
            .order_by("-count")[:8]
        )
        total = sum(r["count"] for r in rows) or 1
        for idx, r in enumerate(rows):
            lvl = r["class_track__level__name_ar"] or ""
            trk = r["class_track__track__name_ar"] or ""
            label = f"{lvl} — {trk}".strip(" —") or "مسار دراسي"
            cnt = r["count"] or 0
            result.append(
                {
                    "name": label,
                    "count": cnt,
                    "percentage": round((cnt / total) * 100.0, 1),
                    "color": palette[idx % len(palette)],
                }
            )
        return result

    if institution_type == "university":
        rows = list(
            _scope_students_qs("university")
            .values("university_college__name_ar", "university_specialization__name_ar")
            .annotate(count=Count("id"))
            .order_by("-count")[:8]
        )
        total = sum(r["count"] for r in rows) or 1
        for idx, r in enumerate(rows):
            col = r["university_college__name_ar"] or ""
            spec = r["university_specialization__name_ar"] or ""
            label = f"{col} — {spec}".strip(" —") or "تخصص جامعي"
            cnt = r["count"] or 0
            result.append(
                {
                    "name": label,
                    "count": cnt,
                    "percentage": round((cnt / total) * 100.0, 1),
                    "color": palette[idx % len(palette)],
                }
            )
        return result

    if institution_type == "institute":
        rows = list(
            _scope_students_qs("institute")
            .values("institute_field__name_ar", "institute_specialization__name_ar")
            .annotate(count=Count("id"))
            .order_by("-count")[:8]
        )
        total = sum(r["count"] for r in rows) or 1
        for idx, r in enumerate(rows):
            fld = r["institute_field__name_ar"] or ""
            spec = r["institute_specialization__name_ar"] or ""
            label = f"{fld} — {spec}".strip(" —") or "تخصص معهد"
            cnt = r["count"] or 0
            result.append(
                {
                    "name": label,
                    "count": cnt,
                    "percentage": round((cnt / total) * 100.0, 1),
                    "color": palette[idx % len(palette)],
                }
            )
        return result

    return result


def get_dashboard_summary(
    user: Any,
    *,
    period: str = "month",
    institution_type: str = "all",
) -> Dict[str, Any]:
    period = period if period in VALID_PERIODS else "month"
    institution_type = institution_type if institution_type in VALID_INSTITUTIONS else "all"
    now = timezone.now()
    period_start = _resolve_period_start(now, period)

    active_year = (
        AcademicYear.objects.filter(is_deleted=False, is_current=True).first()
        or AcademicYear.objects.filter(is_deleted=False, is_active=True).order_by("-id").first()
    )

    all_questions_qs = Question.objects.filter(is_deleted=False)
    exams_qs = Exam.objects.filter(is_deleted=False)
    if institution_type != "all":
        all_questions_qs = all_questions_qs.filter(institution_type=institution_type)
        exams_qs = exams_qs.filter(institution_type=institution_type)

    bank_qs = all_questions_qs.filter(source_origin=Question.SourceOriginChoices.BANK)
    ready_models_qs = all_questions_qs.filter(source_origin=Question.SourceOriginChoices.IMPORTED_MODEL)
    period_bank_qs = bank_qs.filter(created_at__gte=period_start) if period_start else bank_qs

    # Questions metrics
    ecosystem_total = all_questions_qs.count()
    bank_agg = bank_qs.aggregate(
        total=Count("id"),
        approved=Count("id", filter=Q(status=Question.StatusChoices.APPROVED)),
        pending=Count(
            "id",
            filter=Q(
                status__in=[
                    Question.StatusChoices.PENDING,
                    Question.StatusChoices.DEPT_HEAD_REVIEW,
                ]
            ),
        ),
        draft=Count("id", filter=Q(status__in=[Question.StatusChoices.DRAFT, Question.StatusChoices.IMPORTED])),
    )
    bank_total = bank_agg["total"] or 0
    bank_approved = bank_agg["approved"] or 0
    bank_pending = bank_agg["pending"] or 0
    ready_models_total = ready_models_qs.count()
    ecosystem_ready = bank_approved + ready_models_total
    ecosystem_ready_rate = round((ecosystem_ready / ecosystem_total) * 100.0, 1) if ecosystem_total > 0 else 0.0
    bank_approval_rate = round((bank_approved / bank_total) * 100.0, 1) if bank_total > 0 else 0.0

    # Exams & Frozen Keys
    exams_total = exams_qs.count()
    exams_approved = exams_qs.filter(is_approved=True).count()
    exams_approved_rate = round((exams_approved / exams_total) * 100.0, 1) if exams_total > 0 else 0.0
    versions_qs = ExamVersion.objects.filter(is_deleted=False, exam__in=exams_qs)
    versions_total = versions_qs.count()
    frozen_keys = versions_qs.filter(key_status=ExamVersion.KeyStatus.FROZEN).count()
    frozen_rate = round((frozen_keys / versions_total) * 100.0, 1) if versions_total > 0 else 0.0

    # Secret Print Envelopes
    envelopes_qs = ExamPrintEnvelope.objects.filter(is_deleted=False, exam__in=exams_qs)
    env_agg = envelopes_qs.aggregate(
        total=Count("id"),
        planned=Count("id", filter=Q(status=ExamPrintEnvelope.Status.PLANNED)),
        printing=Count("id", filter=Q(status=ExamPrintEnvelope.Status.PRINTING)),
        printed=Count("id", filter=Q(status=ExamPrintEnvelope.Status.PRINTED)),
        verified_sealed=Count("id", filter=Q(status=ExamPrintEnvelope.Status.VERIFIED_SEALED)),
        dispatched=Count("id", filter=Q(status=ExamPrintEnvelope.Status.DISPATCHED)),
        total_sheets=Sum("total_sheets"),
        students_sheets=Sum("students_count"),
        reserve_sheets=Sum("reserve_count"),
    )
    env_total = env_agg["total"] or 0
    env_sealed_or_dispatched = (env_agg["verified_sealed"] or 0) + (env_agg["dispatched"] or 0)

    # Global per-sector question counts (for sector filter bar pills)
    sector_q_raw = {
        r["institution_type"]: r["c"]
        for r in Question.objects.filter(is_deleted=False)
        .values("institution_type")
        .annotate(c=Count("id"))
    }
    sector_counts = {
        "all": sum(sector_q_raw.values()),
        "school": sector_q_raw.get("school", 0),
        "university": sector_q_raw.get("university", 0),
        "institute": sector_q_raw.get("institute", 0),
    }

    # Students Seating & OMR Batches
    total_students_master = _scope_students_qs(institution_type).count()
    total_registrations = StudentExamRegistration.objects.filter(
        is_deleted=False,
        examVersion__is_deleted=False,
        examVersion__exam__in=exams_qs,
    ).count()
    seating_coverage_rate = (
        round(min((total_registrations / total_students_master) * 100.0, 100.0), 1)
        if total_students_master > 0
        else 0.0
    )

    batches_qs = SubmissionBatch.objects.filter(is_deleted=False, exam__in=exams_qs)
    batches_count = batches_qs.count()
    batches_raw = {
        r["status"]: {"batches": r["c"], "papers": r["papers"] or 0}
        for r in batches_qs.values("status").annotate(c=Count("id"), papers=Sum("total_papers"))
    }
    omr_batches_breakdown = [
        {
            "key": meta["key"],
            "label": meta["label"],
            "color": meta["color"],
            "batches": batches_raw.get(meta["key"], {}).get("batches", 0),
            "papers": batches_raw.get(meta["key"], {}).get("papers", 0),
        }
        for meta in OMR_BATCH_STATUS_META
    ]

    submissions_qs = Submission.objects.filter(is_deleted=False, exam__in=exams_qs)
    sub_agg = submissions_qs.aggregate(
        total=Count("id"),
        completed=Count("id", filter=Q(status__in=[Submission.Status.COMPLETED, Submission.Status.REVIEWED])),
        needs_review=Count("id", filter=Q(status=Submission.Status.NEEDS_REVIEW)),
        avg_confidence=Avg("overall_confidence"),
        avg_score=Avg("total_score"),
    )
    raw_conf = sub_agg["avg_confidence"]
    if raw_conf is None:
        avg_confidence = 0.0
    elif 0 < raw_conf <= 1.0:
        avg_confidence = round(float(raw_conf) * 100.0, 1)
    else:
        avg_confidence = round(min(float(raw_conf), 100.0), 1)

    # Sovereign Readiness Radial Rings (3-Color Living Triad)
    radial_rings = [
        {
            "key": "frozen_keys",
            "label": "تجميد مفاتيح النماذج (SHA-256)",
            "short_label": "تشفير المفاتيح",
            "percentage": frozen_rate,
            "done": frozen_keys,
            "total": versions_total,
            "unit": "نموذج",
            "color": "#0174c8",
        },
        {
            "key": "exams_approved",
            "label": "اعتماد الاختبارات الرسمية",
            "short_label": "اعتماد الاختبارات",
            "percentage": exams_approved_rate,
            "done": exams_approved,
            "total": exams_total,
            "unit": "اختبار",
            "color": "#0d9488",
        },
        {
            "key": "seating_coverage",
            "label": "تغطية التسكين الامتحاني",
            "short_label": "تسكين الطلاب",
            "percentage": seating_coverage_rate,
            "done": total_registrations,
            "total": total_students_master,
            "unit": "طالب",
            "color": "#37adf9",
        },
        {
            "key": "bank_approval",
            "label": "اعتماد بنك الأسئلة المحكّم",
            "short_label": "تحكيم البنك",
            "percentage": bank_approval_rate,
            "done": bank_approved,
            "total": bank_total,
            "unit": "سؤال",
            "color": "#d97706",
        },
    ]
    readiness_radial = {
        "overall_score": round(sum(r["percentage"] for r in radial_rings) / len(radial_rings), 1),
        "rings": radial_rings,
    }

    # New Rich Chart Datasets
    geographic_centers = _build_geographic_centers(institution_type)
    print_load_by_governorate, print_load_by_center = _build_print_load_analytics(envelopes_qs)
    curriculum_coverage = _build_curriculum_coverage(institution_type)
    student_tracks = _build_student_tracks(institution_type)
    questions_by_subject = _build_subject_analytics(period_bank_qs if period_bank_qs.exists() else bank_qs, exams_qs, institution_type)

    # Active Exams Overview
    top_exams_qs = (
        exams_qs.select_related("school_subject", "class_subject__school_subject", "subject")
        .annotate(
            versions_count=Count("versions", filter=Q(versions__is_deleted=False), distinct=True),
            frozen_keys_count=Count(
                "versions",
                filter=Q(versions__is_deleted=False, versions__key_status=ExamVersion.KeyStatus.FROZEN),
                distinct=True,
            ),
        )
        .order_by("-is_approved", "-created_at")[:6]
    )
    exam_ids = [e.id for e in top_exams_qs]
    reg_by_exam = {
        row["examVersion__exam_id"]: row["cnt"]
        for row in StudentExamRegistration.objects.filter(
            is_deleted=False,
            examVersion__is_deleted=False,
            examVersion__exam_id__in=exam_ids,
        )
        .values("examVersion__exam_id")
        .annotate(cnt=Count("id"))
    }
    env_by_exam = {
        row["exam_id"]: row
        for row in ExamPrintEnvelope.objects.filter(is_deleted=False, exam_id__in=exam_ids)
        .values("exam_id")
        .annotate(
            total=Count("id"),
            sealed=Count(
                "id",
                filter=Q(
                    status__in=[
                        ExamPrintEnvelope.Status.VERIFIED_SEALED,
                        ExamPrintEnvelope.Status.DISPATCHED,
                    ]
                ),
            ),
            sheets=Sum("total_sheets"),
        )
    }

    exams_overview: List[Dict[str, Any]] = []
    for ex in top_exams_qs:
        e_env = env_by_exam.get(ex.id, {})
        e_tot = e_env.get("total", 0) or 0
        e_seal = e_env.get("sealed", 0) or 0
        exams_overview.append(
            {
                "id": ex.id,
                "title": ex.title,
                "unique_code": ex.uniqueCode,
                "subject_name": ex.resolved_subject_name or "عام",
                "creation_mode_label": "نماذج وزارية جاهزة" if ex.creation_mode == "imported_models" else "مولّد من البنك",
                "is_approved": bool(ex.is_approved),
                "versions_count": ex.versions_count or 0,
                "frozen_keys_count": ex.frozen_keys_count or 0,
                "registrations_count": reg_by_exam.get(ex.id, 0),
                "envelopes_total": e_tot,
                "envelopes_sealed": e_seal,
                "envelopes_progress_pct": round((e_seal / e_tot) * 100.0, 1) if e_tot > 0 else 0.0,
                "total_sheets": e_env.get("sheets", 0) or 0,
            }
        )

    # Classic Distributions (use full ecosystem so charts are richly populated)
    question_types = _compute_type_distribution(all_questions_qs, ecosystem_total)
    difficulty_distribution = _compute_difficulty_distribution(all_questions_qs, ecosystem_total)
    bloom_distribution = _compute_bloom_distribution(all_questions_qs, ecosystem_total)

    # Recent Questions (prioritize bank questions, multi-institution subject/lesson aware)
    recent_source_qs = bank_qs if bank_total > 0 else all_questions_qs
    recent_qs = (
        recent_source_qs.select_related(
            "school_lesson",
            "school_lesson__school_subject",
            "school_lesson__unit",
            "school_lesson__unit__school_subject",
            "school_lesson__unit__class_subject__school_subject",
            "lesson",
            "lesson__subject",
            "lesson__unit",
            "lesson__unit__semester_subject__fk_subject",
            "lesson__unit__semester_subject__course",
            "institute_lesson",
            "institute_lesson__subject",
            "institute_lesson__unit",
            "institute_lesson__unit__subject",
        )
        .order_by("-created_at")[:5]
    )
    diff_labels_map = {1: "سهل", 2: "متوسط", 3: "صعب"}
    recent_questions = []
    for q in recent_qs:
        clean_content = _strip_html(q.content) or (q.description or "سؤال بدون نص")
        subject_name, lesson_name = _resolve_question_subject_and_lesson(q)
        recent_questions.append(
            {
                "id": q.id,
                "title": clean_content[:72] + ("…" if len(clean_content) > 72 else ""),
                "subject": subject_name,
                "lesson": lesson_name,
                "type": QUESTION_TYPE_LABELS.get(q.questionType, q.questionType or "سؤال"),
                "difficulty": diff_labels_map.get(q.difficulty, "متوسط"),
                "status": q.status or "مسودة",
                "created_at": timezone.localtime(q.created_at).isoformat() if q.created_at else "",
            }
        )

    # Real AuditLog Recent Activities (scoped accurately without ID-slice truncation)
    audit_base = AuditLog.objects.filter(is_deleted=False).select_related("user").order_by("-created_at")
    if institution_type == "all":
        audit_logs_list = list(audit_base[:6])
    else:
        candidates = list(audit_base[:40])
        cand_q_ids = {int(l.resource_id) for l in candidates if l.resource_type == "Question" and str(l.resource_id).isdigit()}
        cand_e_ids = {int(l.resource_id) for l in candidates if l.resource_type == "Exam" and str(l.resource_id).isdigit()}
        cand_m_ids = {int(l.resource_id) for l in candidates if l.resource_type == "AcademicMediaAsset" and str(l.resource_id).isdigit()}
        cand_w_ids = {int(l.resource_id) for l in candidates if l.resource_type == "QuestionApprovalWorkflow" and str(l.resource_id).isdigit()}

        valid_q_ids = set(all_questions_qs.filter(id__in=cand_q_ids).values_list("id", flat=True)) if cand_q_ids else set()
        valid_e_ids = set(exams_qs.filter(id__in=cand_e_ids).values_list("id", flat=True)) if cand_e_ids else set()
        valid_m_ids = (
            set(AcademicMediaAsset.objects.filter(is_deleted=False, institution_type=institution_type, id__in=cand_m_ids).values_list("id", flat=True))
            if cand_m_ids
            else set()
        )
        valid_w_ids = (
            set(
                QuestionApprovalWorkflow.objects.filter(
                    is_deleted=False,
                    institution_type__in=["all", institution_type],
                    id__in=cand_w_ids,
                ).values_list("id", flat=True)
            )
            if cand_w_ids
            else set()
        )

        audit_logs_list = []
        for l in candidates:
            rid = int(l.resource_id) if str(l.resource_id).isdigit() else None
            if (
                (l.resource_type == "Question" and rid in valid_q_ids)
                or (l.resource_type == "Exam" and rid in valid_e_ids)
                or (l.resource_type == "AcademicMediaAsset" and rid in valid_m_ids)
                or (l.resource_type == "QuestionApprovalWorkflow" and rid in valid_w_ids)
            ):
                audit_logs_list.append(l)
                if len(audit_logs_list) >= 6:
                    break

    recent_activities = []
    for log in audit_logs_list:
        local_dt = timezone.localtime(log.created_at) if log.created_at else None
        recent_activities.append(
            {
                "id": log.id,
                "action": log.description or f"{log.action} ({log.resource_type} #{log.resource_id})",
                "action_badge": log.action,
                "user": _format_user_name(log.user),
                "time": local_dt.strftime("%Y-%m-%d %H:%M") if local_dt else "",
                "timestamp": local_dt.isoformat() if local_dt else "",
                "color": AUDIT_COLOR_MAP.get(log.action, "indigo"),
            }
        )

    # Top Contributors (across ecosystem so leaderboard is never empty)
    contributors = (
        all_questions_qs.filter(createdBy__isnull=False)
        .values("createdBy__id", "createdBy__first_name", "createdBy__last_name", "createdBy__username")
        .annotate(questions_count=Count("id"))
        .order_by("-questions_count")[:4]
    )
    avatar_colors = ["#0174c8", "#0d9488", "#d97706", "#064f86"]
    top_contributors = []
    for idx, c in enumerate(contributors):
        name = (
            f"{c['createdBy__first_name'] or ''} {c['createdBy__last_name'] or ''}".strip()
            or c["createdBy__username"]
            or f"مستخدم #{c['createdBy__id']}"
        )
        initials = "".join([w[0] for w in name.split()[:2]]).upper() if name else "م"
        top_contributors.append(
            {
                "id": c["createdBy__id"],
                "name": name,
                "initials": initials,
                "role": "مُعدّ ومراجع أسئلة",
                "questions_count": c["questions_count"],
                "questionsCount": c["questions_count"],
                "avatar_color": avatar_colors[idx % len(avatar_colors)],
                "avatarColor": avatar_colors[idx % len(avatar_colors)],
            }
        )

    return {
        "context": {
            "period": period,
            "institution_type": institution_type,
            "academic_year": str(active_year) if active_year else "",
            "generated_time": timezone.localtime(now).strftime("%H:%M"),
            "sector_counts": sector_counts,
        },
        "stats": {
            "total_questions": ecosystem_total,
            "bank_questions": bank_total,
            "ready_model_questions": ready_models_total,
            "approved_questions": ecosystem_ready,
            "bank_approved": bank_approved,
            "pending_questions": bank_pending,
            "generated_exams": exams_total,
            "total_versions": versions_total,
            "frozen_keys": frozen_keys,
            "frozen_rate": frozen_rate,
            "ecosystem_ready_rate": ecosystem_ready_rate,
            "total_centers": geographic_centers["total_centers"],
            "governorates_count": geographic_centers["governorates_count"],
            "total_envelopes": env_total,
            "sealed_envelopes": env_sealed_or_dispatched,
            "total_sheets": env_agg["total_sheets"] or 0,
            "total_registrations": total_registrations,
            "total_students": total_students_master,
            "seating_coverage_rate": seating_coverage_rate,
            "omr_batches_count": batches_count,
            "omr_needs_review": sub_agg["needs_review"] or 0,
            "omr_avg_confidence": avg_confidence,
        },
        "print_envelopes": {
            "total": env_total,
            "planned": env_agg["planned"] or 0,
            "printing": env_agg["printing"] or 0,
            "printed": env_agg["printed"] or 0,
            "verified_sealed": env_agg["verified_sealed"] or 0,
            "dispatched": env_agg["dispatched"] or 0,
            "total_sheets": env_agg["total_sheets"] or 0,
            "reserve_sheets": env_agg["reserve_sheets"] or 0,
        },
        "questions_by_subject": questions_by_subject,
        "question_types": question_types,
        "difficulty_distribution": difficulty_distribution,
        "bloom_distribution": bloom_distribution,
        "geographic_centers": geographic_centers,
        "readiness_radial": readiness_radial,
        "print_load_by_governorate": print_load_by_governorate,
        "print_load_by_center": print_load_by_center,
        "curriculum_coverage": curriculum_coverage,
        "student_tracks": student_tracks,
        "omr_batches_breakdown": omr_batches_breakdown,
        "exams_overview": exams_overview,
        "recent_questions": recent_questions,
        "recent_activities": recent_activities,
        "top_contributors": top_contributors,
    }
