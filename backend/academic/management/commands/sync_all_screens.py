"""
Unified Self-Contained Platform Screens & Sync Bootstrapper (sync_all_screens)
==============================================================================
THE single canonical source of truth for registering, updating, ordering,
granting permissions, deduplicating, and cleaning up ALL screens & sync targets
across the entire platform:
  - System 8: Common Setup, Schools, Universities, Institutes & Geo Hierarchy
  - System 4: OMR Engine (including External Calibrator & Telemetry)
  - System 3: Exams, Printing, Ready Archive, Print Settings, Dispatch & Exclusions
  - System 2: Approval Workflows & Default Workflow Seed
  - System 5: Reports (14 active reports)
  - System 9: Control Gate Direct Sync Screen + 29 Gate Sync Factories

100% self-contained (zero dependency on legacy scripts) & 100% idempotent.
Safe for any developer to run repeatedly after every `git pull` / `migrate`:
    python3 backend/manage.py sync_all_screens
"""

from __future__ import annotations

from collections import defaultdict

from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import BaseCommand, call_command
from django.db import IntegrityError, connections, router, transaction

from OpenSoftCoreV41.screens.models.screen import Screen
from OpenSoftCoreV41.screens.models.system import System

# Runtime toggle controlled by --skip-existing CLI flag
_SKIP_EXISTING: bool = False


# ─────────────────────────────────────────────────────────────────────────────
# Obsolete / retired screens that must never resurface as phantom sidebar items
# ─────────────────────────────────────────────────────────────────────────────
OBSOLETE_ROUTES = (
    "learning-outcomes",
    "reports-alignment-matrix",
    "educational-stages",
    "omr-system-folder",
    "omr-dashboard",
    "institutes-admission-requirements",
    "institutes-batches",
    "institutes-short-courses",
    "institutes-special-tracks",
    "school-sections",
)

OBSOLETE_COMPONENTS = (
    "EducationalStagesView",
    "OMRDashboardView",
    "InstituteAdmissionRequirementsView",
    "InstituteBatchesView",
    "InstituteShortCoursesView",
    "InstituteSpecialTracksView",
    "SchoolSectionsView",
)

OBSOLETE_IDS = (39, 42)


# ─────────────────────────────────────────────────────────────────────────────
# Canonical Screen Catalogs (Single Source of Truth)
# ─────────────────────────────────────────────────────────────────────────────
COMMON_ACADEMIC_SCREENS = [
    {
        "id": 69,
        "route": "organizations",
        "component": "OrganizationTree",
        "name_ar": "هيكلية المؤسسات التعليمية",
        "name_en": "Educational Institutions Structure",
        "icon": "sitemap",
        "view": "OrganizationMVS",
        "main_model": "Organization",
        "order": 1,
        "fields": [
            {"icon": "layers", "name": "company_level", "index": 1, "label": "المستوى الإداري", "name_list": "CompanyLevelFilterChoices"},
            {"icon": "sitemap", "name": "fk_parent_organization", "index": 2, "label": "الجهة الأم", "name_list": "Organization"},
            {"icon": "earth", "name": "fk_country", "index": 3, "label": "الدولة", "name_list": "Country"},
            {"icon": "map-marker", "name": "fk_governorate", "index": 4, "label": "المحافظة", "name_list": "Governorate"},
            {"icon": "city", "name": "fk_directorate", "index": 5, "label": "المديرية", "name_list": "Directorate"},
            {"icon": "map-marker-radius", "name": "fk_region", "index": 6, "label": "المنطقة / العزلة", "name_list": "Region"},
            {"icon": "label", "name": "name_ar", "index": 7, "label": "اسم المنشأة (عربي)", "required": True},
            {"icon": "label", "name": "name_en", "index": 8, "label": "اسم المنشأة (إنجليزي)"},
            {"icon": "office-building", "name": "branch_no", "index": 9, "label": "رقم الفرع"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 10, "label": "نشط"},
        ],
    },
    {
        "id": 32,
        "route": "academic-years",
        "component": "AcademicYearsView",
        "name_ar": "الأعوام الدراسية",
        "name_en": "Academic Years",
        "icon": "calendar-clock",
        "view": "AcademicYearMVS",
        "main_model": "AcademicYear",
        "order": 2,
        "fields": [
            {"icon": "calendar-text", "name": "hijri_year", "index": 1, "label": "السنة الهجرية", "required": True},
            {"icon": "calendar-month", "name": "gregorian_year", "index": 2, "label": "السنة الميلادية", "required": True},
            {"icon": "calendar-check", "name": "is_current", "index": 3, "label": "السنة الحالية"},
            {"icon": "lock-outline", "name": "is_closed", "index": 4, "label": "مغلقة"},
        ],
    },
    {
        "id": 68,
        "route": "students-master",
        "component": "StudentsView",
        "name_ar": "الطلاب",
        "name_en": "Students",
        "icon": "account-school",
        "view": "StudentMVS",
        "main_model": "Student",
        "order": 3,
        "fields": [
            {"icon": "domain", "name": "organization", "index": 1, "label": "المدرسة / الكلية / المؤسسة", "name_list": "Organization"},
            {"icon": "identifier", "name": "academic_number", "index": 2, "label": "الرقم الأكاديمي / رقم القيد", "required": True},
            {"icon": "account", "name": "name_ar", "index": 3, "label": "اسم الطالب (عربي)", "required": True},
            {"icon": "account", "name": "name_en", "index": 4, "label": "اسم الطالب (إنجليزي)"},
            {"icon": "gender-male-female", "name": "gender", "index": 5, "label": "الجنس", "required": True},
            {"icon": "calendar", "name": "birthdate", "index": 6, "label": "تاريخ الميلاد"},
            {"icon": "map-marker", "name": "birth_place", "index": 7, "label": "مكان الميلاد"},
            {"icon": "flag", "name": "country", "index": 8, "label": "الدولة / الجنسية", "name_list": "Country"},
            {"icon": "city", "name": "directorate", "index": 9, "label": "المديرية", "name_list": "Directorate"},
            {"icon": "phone", "name": "phone_number", "index": 10, "label": "رقم الهاتف"},
            {"icon": "home", "name": "address", "index": 11, "label": "العنوان ومحل الإقامة"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 12, "label": "نشط"},
        ],
    },
]

SCHOOL_SCREENS = [
    {
        "id": 41,
        "route": "levels",
        "component": "LevelsView",
        "name_ar": "الصفوف الدراسية",
        "name_en": "School Levels",
        "icon": "bookshelf",
        "view": "SchoolLevelMVS",
        "main_model": "SchoolLevel",
        "order": 1,
        "fields": [
            {"icon": "school", "name": "stage", "index": 1, "label": "المرحلة الدراسية", "name_list": "ClassPhase", "required": True},
            {"icon": "code-tags", "name": "code", "index": 2, "label": "رمز الصف"},
            {"icon": "abjad-arabic", "name": "name_ar", "index": 3, "label": "اسم الصف (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 4, "label": "اسم الصف (إنجليزي)"},
            {"icon": "star", "name": "level_type", "index": 5, "label": "نوع الصف", "name_list": "ClassType", "required": True},
            {"icon": "sort-numeric-ascending", "name": "order", "index": 6, "label": "ترتيب الصف", "required": True},
            {"icon": "bank", "name": "ministerial", "index": 7, "label": "صف وزاري"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 8, "label": "مفعل"},
            {"icon": "note-text", "name": "note", "index": 9, "label": "ملاحظات"},
        ],
    },
    {
        "id": 40,
        "route": "tracks",
        "component": "TracksView",
        "name_ar": "المسارات التعليمية",
        "name_en": "School Tracks",
        "icon": "source-branch",
        "view": "SchoolTrackMVS",
        "main_model": "SchoolTrack",
        "order": 2,
        "fields": [
            {"icon": "abjad-arabic", "name": "name_ar", "index": 1, "label": "اسم المسار (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 2, "label": "اسم المسار (إنجليزي)"},
            {"icon": "code-tags", "name": "code", "index": 3, "label": "كود المسار", "required": True},
            {"icon": "note-text", "name": "note", "index": 4, "label": "ملاحظات"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 5, "label": "نشط"},
        ],
    },
    {
        "id": 38,
        "route": "class-tracks",
        "component": "ClassTracksView",
        "name_ar": "مسارات الصفوف",
        "name_en": "School Class Tracks",
        "icon": "routes",
        "view": "SchoolClassTrackMVS",
        "main_model": "SchoolClassTrack",
        "order": 3,
        "fields": [
            {"icon": "bookshelf", "name": "level", "index": 1, "label": "الصف الدراسي", "name_list": "SchoolLevel", "required": True},
            {"icon": "source-branch", "name": "track", "index": 2, "label": "المسار التعليمي", "name_list": "SchoolTrack", "required": True},
            {"icon": "star-outline", "name": "is_default", "index": 3, "label": "مسار افتراضي"},
            {"icon": "note-text", "name": "note", "index": 4, "label": "ملاحظات"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 5, "label": "نشط"},
        ],
    },
    {
        "id": 33,
        "route": "subjects",
        "component": "SubjectsView",
        "name_ar": "المواد الدراسية",
        "name_en": "School Subjects",
        "icon": "book-open-page-variant",
        "view": "SchoolSubjectMVS",
        "main_model": "SchoolSubject",
        "order": 4,
        "fields": [
            {"icon": "abjad-arabic", "name": "name_ar", "index": 1, "label": "اسم المادة (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 2, "label": "اسم المادة (إنجليزي)"},
            {"icon": "barcode", "name": "subject_code", "index": 3, "label": "كود المادة الوزاري"},
            {"icon": "sort-numeric-ascending", "name": "subject_order", "index": 4, "label": "ترتيب المادة"},
            {"icon": "bank", "name": "is_ministerial", "index": 5, "label": "مادة وزارية"},
            {"icon": "text-box-check-outline", "name": "is_detailed", "index": 6, "label": "تفصيلي (تُفصّل درجاته)"},
            {"icon": "note-text", "name": "note", "index": 7, "label": "ملاحظات"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 8, "label": "حالة التفعيل"},
        ],
    },
    {"id": None, "route": "exam-types", "component": "ExamTypesView", "name_ar": "أنواع الدرجات", "name_en": "Grade Types", "icon": "format-list-bulleted-type", "view": "SchoolTypeOfGradeMVS", "main_model": "SchoolTypeOfGrade", "order": 5, "fields": [
        {"icon": "abjad-arabic", "name": "name_ar", "index": 1, "label": "اسم البند (عربي)", "required": True},
        {"icon": "alpha-e", "name": "name_en", "index": 2, "label": "اسم البند (إنجليزي)"},
        {"icon": "tag-outline", "name": "category", "index": 3, "label": "تصنيف البند", "name_list": "GradeCategoryChoice"},
        {"icon": "barcode", "name": "code", "index": 4, "label": "رمز البند"},
        {"icon": "sort-numeric-ascending", "name": "order", "index": 5, "label": "ترتيب البند"},
        {"icon": "text", "name": "description", "index": 6, "label": "الوصف"},
        {"icon": "check-circle-outline", "name": "is_active", "index": 7, "label": "نشط"},
    ]},
    {"id": None, "route": "mark-systems", "component": "MarkSystemsView", "name_ar": "أنظمة الدرجات", "name_en": "Marks Systems", "icon": "chart-box-outline", "view": "SchoolMarksSystemMVS", "main_model": "SchoolMarksSystem", "order": 6, "fields": [
        {"icon": "abjad-arabic", "name": "name", "index": 1, "label": "اسم نظام الدرجات", "required": True},
        {"icon": "format-list-numbered", "name": "num_number", "index": 2, "label": "عدد بنود التوزيع", "required": True},
        {"icon": "numeric-9-plus-box-outline", "name": "max_grade", "index": 3, "label": "النهاية العظمى", "required": True},
        {"icon": "numeric-1-box-outline", "name": "min_grade", "index": 4, "label": "النهاية الصغرى", "required": True},
        {"icon": "check-all", "name": "requires_double_entry", "index": 5, "label": "يتطلب إدخال مزدوج"},
        {"icon": "check-circle-outline", "name": "is_active", "index": 6, "label": "نشط"},
    ]},
    {
        "id": 63,
        "route": "class-subjects",
        "component": "ClassSubjectsView",
        "name_ar": "مواد مسار الصف",
        "name_en": "School Class Subjects",
        "icon": "link-variant",
        "view": "SchoolClassSubjectMVS",
        "main_model": "SchoolClassSubject",
        "order": 7,
        "fields": [
            {"icon": "routes", "name": "class_track", "index": 1, "label": "مسار الصف", "name_list": "SchoolClassTrack", "required": True},
            {"icon": "book-open-page-variant", "name": "school_subject", "index": 2, "label": "المادة الدراسية المدرسية", "name_list": "SchoolSubject", "required": True},
            {"icon": "chart-box-outline", "name": "marks_system", "index": 3, "label": "نظام الدرجات", "name_list": "SchoolMarksSystem"},
            {"icon": "numeric-1-box-outline", "name": "min_score", "index": 4, "label": "درجة الصغرى (الرسوب)"},
            {"icon": "numeric-9-plus-box-outline", "name": "max_score", "index": 5, "label": "الدرجة الكبرى"},
            {"icon": "plus-box-outline", "name": "added_to_total", "index": 6, "label": "مضاف إلى المجموع"},
            {"icon": "checkbox-blank-outline", "name": "optional", "index": 7, "label": "اختياري"},
            {"icon": "alert-octagon-outline", "name": "is_core_subject", "index": 8, "label": "مادة رسوب كلي"},
            {"icon": "sort-ascending", "name": "priority_weight", "index": 9, "label": "وزن الأولوية للرأفة"},
            {"icon": "check-all", "name": "requires_double_entry", "index": 10, "label": "يتطلب إدخال مزدوج"},
            {"icon": "note-text", "name": "note", "index": 11, "label": "ملاحظات"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 12, "label": "نشط"},
        ],
    },
    {
        "id": 37,
        "route": "semesters",
        "component": "SemestersView",
        "name_ar": "الفصول الدراسية",
        "name_en": "School Semesters",
        "icon": "calendar-range",
        "view": "UniversitySemesterMVS",
        "main_model": "UniversitySemester",
        "order": 8,
        "fields": [
            {"icon": "abjad-arabic", "name": "name_ar", "index": 1, "label": "اسم الفصل الدراسي (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 2, "label": "اسم الفصل الدراسي (إنجليزي)"},
            {"icon": "sort-numeric-ascending", "name": "order", "index": 3, "label": "ترتيب الفصل"},
            {"icon": "calendar-check", "name": "is_current", "index": 4, "label": "الفصل الحالي"},
            {"icon": "note-text", "name": "note", "index": 5, "label": "الملاحظة"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 6, "label": "نشط"},
        ],
    },
    {
        "id": 36,
        "route": "units",
        "component": "UnitsView",
        "name_ar": "الوحدات الدراسية",
        "name_en": "School Units",
        "icon": "book-multiple",
        "view": "SchoolUnitMVS",
        "main_model": "SchoolUnit",
        "order": 9,
        "fields": [
            {"icon": "book-open-page-variant", "name": "school_subject", "index": 1, "label": "المادة الدراسية", "name_list": "SubjectByClassTrack", "required": True},
            {"icon": "calendar-range", "name": "semester", "index": 2, "label": "الفصل الدراسي", "name_list": "Semester"},
            {"icon": "abjad-arabic", "name": "name_ar", "index": 3, "label": "اسم الوحدة (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 4, "label": "اسم الوحدة (إنجليزي)"},
            {"icon": "sort-numeric-ascending", "name": "order", "index": 5, "label": "الترتيب"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 6, "label": "مفعل"},
        ],
    },
    {
        "id": 35,
        "route": "lessons",
        "component": "LessonsView",
        "name_ar": "الدروس",
        "name_en": "School Lessons",
        "icon": "bookmark-multiple",
        "view": "SchoolLessonMVS",
        "main_model": "SchoolLesson",
        "order": 10,
        "fields": [
            {"icon": "book-open-page-variant", "name": "school_subject", "index": 1, "label": "المادة الدراسية", "name_list": "SubjectByClassTrack", "required": True},
            {"icon": "folder-outline", "name": "unit", "index": 2, "label": "الوحدة الدراسية", "name_list": "SchoolUnit", "required": True},
            {"icon": "abjad-arabic", "name": "name_ar", "index": 3, "label": "اسم الدرس (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 4, "label": "اسم الدرس (إنجليزي)"},
            {"icon": "sort-numeric-ascending", "name": "order", "index": 5, "label": "الترتيب"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 6, "label": "مفعل"},
        ],
    },
    {
        "id": None,
        "route": "school-exam-periods",
        "component": "SchoolExamPeriodsView",
        "name_ar": "الفترات الامتحانية المدرسية",
        "name_en": "School Exam Periods",
        "icon": "calendar-range",
        "view": "SchoolExamPeriodMVS",
        "main_model": "SchoolExamPeriod",
        "order": 11,
        "fields": [
            {"icon": "format-list-numbered", "name": "period", "index": 1, "label": "الفترة", "name_list": "ExamPeriodChoice", "required": True},
            {"icon": "clock-start", "name": "start_at", "index": 2, "label": "وقت البداية", "required": True},
            {"icon": "clock-end", "name": "end_at", "index": 3, "label": "وقت النهاية", "required": True},
        ],
    },
    {
        "id": None,
        "route": "exam-centers",
        "component": "ExamCentersView",
        "name_ar": "المراكز الامتحانية",
        "name_en": "Exam Centers",
        "icon": "office-building-marker-outline",
        "view": "ExamCenterMVS",
        "main_model": "ExamCenter",
        "order": 12,
        "fields": [
            {"icon": "identifier", "name": "code", "index": 1, "label": "رمز المركز", "required": True},
            {"icon": "office-building-marker-outline", "name": "name_ar", "index": 2, "label": "اسم المركز الامتحاني"},
            {"icon": "calendar-range", "name": "academic_year", "index": 3, "label": "العام الدراسي", "name_list": "AcademicYear", "required": True},
            {"icon": "map-marker-outline", "name": "governorate", "index": 4, "label": "المحافظة", "name_list": "Governorate", "required": True},
            {"icon": "map-marker-radius-outline", "name": "directorate", "index": 5, "label": "المديرية", "name_list": "Directorate"},
            {"icon": "school-outline", "name": "organization", "index": 6, "label": "المدرسة المستضيفة / مقر المركز", "name_list": "Organization", "required": True},
            {"icon": "account-tie-outline", "name": "manager_name", "index": 7, "label": "اسم مدير المركز"},
            {"icon": "account-group-outline", "name": "students_capacity", "index": 8, "label": "سعة الطلاب"},
            {"icon": "account-plus-outline", "name": "reserve_capacity", "index": 9, "label": "السعة الاحتياطية"},
            {"icon": "door-open", "name": "committees_num", "index": 10, "label": "عدد اللجان"},
            {"icon": "account-supervisor-outline", "name": "teacher_committee_capacity", "index": 11, "label": "عدد المراقبين"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 12, "label": "مفعل"},
            {"icon": "backup-restore", "name": "is_backup", "index": 13, "label": "احتياطي"},
            {"icon": "shield-plus-outline", "name": "use_reserve_capacity", "index": 14, "label": "استخدام الاحتياط"},
        ],
    },
]

UNIVERSITY_SCREENS = [
    {
        "id": 74,
        "route": "colleges",
        "component": "CollegesView",
        "name_ar": "الكليات الجامعية",
        "name_en": "Colleges",
        "icon": "school",
        "view": "UniversityCollegeMVS",
        "main_model": "UniversityCollege",
        "order": 1,
        "fields": [
            {"icon": "barcode", "name": "college_no", "index": 1, "label": "رقم الكلية"},
            {"icon": "abjad-arabic", "name": "name_ar", "index": 2, "label": "اسم الكلية (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 3, "label": "اسم الكلية (إنجليزي)"},
            {"icon": "sort-numeric-ascending", "name": "highest_level", "index": 4, "label": "أعلى مستوى"},
            {"icon": "calendar-range", "name": "first_year", "index": 5, "label": "سنة التأسيس"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 6, "label": "نشط"},
        ],
    },
    {
        "id": 75,
        "route": "departments",
        "component": "DepartmentsView",
        "name_ar": "الأقسام الأكاديمية",
        "name_en": "Academic Departments",
        "icon": "domain",
        "view": "UniversityDepartmentMVS",
        "main_model": "UniversityDepartment",
        "order": 2,
        "fields": [
            {"icon": "school", "name": "fk_college", "index": 1, "label": "الكلية", "name_list": "UniversityCollege", "required": True},
            {"icon": "abjad-arabic", "name": "name_ar", "index": 2, "label": "اسم القسم (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 3, "label": "اسم القسم (إنجليزي)"},
            {"icon": "barcode", "name": "section_code", "index": 4, "label": "كود القسم"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 5, "label": "نشط"},
        ],
    },
    {
        "id": 80,
        "route": "specializations",
        "component": "SpecializationsView",
        "name_ar": "التخصصات والبرامج الأكاديمية",
        "name_en": "Specializations",
        "icon": "book-open-variant",
        "view": "UniversitySpecializationMVS",
        "main_model": "UniversitySpecialization",
        "order": 3,
        "fields": [
            {"icon": "school", "name": "fk_college", "index": 1, "label": "الكلية", "name_list": "UniversityCollege", "required": True},
            {"icon": "domain", "name": "fk_section", "index": 2, "label": "القسم الأكاديمي", "name_list": "UniversityDepartment"},
            {"icon": "abjad-arabic", "name": "name_ar", "index": 3, "label": "اسم التخصص (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 4, "label": "اسم التخصص (إنجليزي)"},
            {"icon": "barcode", "name": "specialization_code", "index": 5, "label": "كود التخصص"},
            {"icon": "calendar-range", "name": "number_of_levels", "index": 6, "label": "عدد المستويات"},
            {"icon": "calendar-clock", "name": "number_of_semester_each_level", "index": 7, "label": "عدد الفصول لكل مستوى"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 8, "label": "نشط"},
        ],
    },
    {
        "id": 76,
        "route": "educational-levels",
        "component": "EducationalLevelsView",
        "name_ar": "الدرجات والمستويات التعليمية",
        "name_en": "University Levels",
        "icon": "certificate",
        "view": "UniversityLevelMVS",
        "main_model": "UniversityLevel",
        "order": 4,
        "fields": [
            {"icon": "abjad-arabic", "name": "name_ar", "index": 1, "label": "اسم المستوى / الدرجة (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 2, "label": "اسم المستوى / الدرجة (إنجليزي)"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 3, "label": "نشط"},
        ],
    },
    {
        "id": 77,
        "route": "study-systems",
        "component": "StudySystemsView",
        "name_ar": "أنظمة الدراسة",
        "name_en": "Study Systems",
        "icon": "cog-transfer",
        "view": "UniversityStudySystemMVS",
        "main_model": "UniversityStudySystem",
        "order": 5,
        "fields": [
            {"icon": "abjad-arabic", "name": "name_ar", "index": 1, "label": "اسم النظام (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 2, "label": "اسم النظام (إنجليزي)"},
            {"icon": "barcode", "name": "unified_code", "index": 3, "label": "الكود الموحد"},
            {"icon": "palette", "name": "banner_color", "index": 4, "label": "لون التمييز"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 5, "label": "نشط"},
        ],
    },
    {
        "id": 78,
        "route": "grading-systems",
        "component": "GradingSystemsView",
        "name_ar": "الأنظمة التقديرية والدرجات",
        "name_en": "Grading Systems",
        "icon": "chart-box-outline",
        "view": "UniversityGradingSystemMVS",
        "main_model": "UniversityGradingSystem",
        "order": 6,
        "fields": [
            {"icon": "abjad-arabic", "name": "name_ar", "index": 1, "label": "اسم النظام (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 2, "label": "اسم النظام (إنجليزي)"},
            {"icon": "counter", "name": "grade_total", "index": 3, "label": "المجموع الكلي"},
            {"icon": "check-decagram-outline", "name": "success_grade", "index": 4, "label": "درجة النجاح"},
            {"icon": "format-list-numbered", "name": "grade_system_type", "index": 5, "label": "نوع النظام التقديري", "name_list": "GradeSystemTypeChoices"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 6, "label": "نشط"},
        ],
    },
    {
        "id": 85,
        "route": "university-courses",
        "component": "UniversityCoursesView",
        "name_ar": "المقررات الجامعية",
        "name_en": "University Courses",
        "icon": "book-education",
        "view": "UniversityCourseMVS",
        "main_model": "UniversityCourse",
        "order": 7,
        "fields": [
            {"icon": "barcode", "name": "course_code", "index": 1, "label": "كود المقرر الأكاديمي", "required": True},
            {"icon": "abjad-arabic", "name": "name_ar", "index": 2, "label": "اسم المقرر (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 3, "label": "اسم المقرر (إنجليزي)"},
            {"icon": "school", "name": "college", "index": 4, "label": "الكلية", "name_list": "UniversityCollege"},
            {"icon": "domain", "name": "department", "index": 5, "label": "القسم الأكاديمي", "name_list": "UniversityDepartment"},
            {"icon": "counter", "name": "credit_hours", "index": 6, "label": "الساعات المعتمدة"},
            {"icon": "book-clock", "name": "lecture_hours", "index": 7, "label": "ساعات المحاضرة (نظري)"},
            {"icon": "flask", "name": "lab_hours", "index": 8, "label": "ساعات المختبر (عملي)"},
            {"icon": "link-variant", "name": "prerequisite_course", "index": 9, "label": "المتطلب السابق", "name_list": "UniversityCourse"},
            {"icon": "format-list-bulleted-type", "name": "course_type", "index": 10, "label": "نوع المتطلب"},
            {"icon": "text", "name": "description", "index": 11, "label": "الوصف ومفردات المقرر"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 12, "label": "حالة التفعيل"},
        ],
    },
    {
        "id": 81,
        "route": "semester-subjects",
        "component": "SemesterSubjectsView",
        "name_ar": "مقررات الفصول والتخصصات",
        "name_en": "Semester Subjects",
        "icon": "book-cog",
        "view": "UniversitySemesterSubjectMVS",
        "main_model": "UniversitySemesterSubject",
        "order": 8,
        "fields": [
            {"icon": "book-open-variant", "name": "fk_specialization", "index": 1, "label": "التخصص الأكاديمي", "name_list": "UniversitySpecialization", "required": True},
            {"icon": "book-education-outline", "name": "course", "index": 2, "label": "المقرر الجامعي", "name_list": "UniversityCourse"},
            {"icon": "stairs", "name": "level", "index": 3, "label": "المستوى الدراسي", "name_list": "UniversityLevel"},
            {"icon": "calendar-range", "name": "semester", "index": 4, "label": "الفصل الدراسي", "name_list": "UniversitySemester"},
            {"icon": "clock-outline", "name": "number_of_hours", "index": 5, "label": "عدد الساعات المعتمدة"},
            {"icon": "star-outline", "name": "is_core_subject", "index": 6, "label": "مادة أساسية"},
            {"icon": "alert-circle-outline", "name": "is_failed", "index": 7, "label": "يرسب الطالب في المستوى عند رسوبه في هذه المادة"},
            {"icon": "chart-box-outline", "name": "fk_grading_system_june", "index": 8, "label": "نظام الدرجات للملتحقين بنظام العام", "name_list": "UniversityGradingSystem"},
            {"icon": "chart-box-outline", "name": "fk_grading_system_october", "index": 9, "label": "نظام الدرجات للملتحقين بدور أكتوبر", "name_list": "UniversityGradingSystem"},
            {"icon": "chart-box-outline", "name": "fk_grading_system_exempted", "index": 10, "label": "نظام الدرجات للمعفيين", "name_list": "UniversityGradingSystem"},
            {"icon": "chart-box-outline", "name": "fk_grading_system_withdrawn", "index": 11, "label": "نظام الدرجات للمتنازلين", "name_list": "UniversityGradingSystem"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 12, "label": "حالة التفعيل"},
        ],
    },
    {
        "id": 51,
        "route": "exam-periods",
        "component": "ExamPeriodsView",
        "name_ar": "الفترات الامتحانية",
        "name_en": "Exam Periods",
        "icon": "clock-outline",
        "view": "ExamPeriodMVS",
        "main_model": "UniversityExamPeriod",
        "order": 9,
        "fields": [
            {"icon": "calendar-range", "name": "fk_semester", "index": 1, "label": "الفصل الدراسي الجامعي", "name_list": "UniversitySemester", "required": True},
            {"icon": "abjad-arabic", "name": "name_ar", "index": 2, "label": "الاسم (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 3, "label": "الاسم (إنجليزي)"},
            {"icon": "sort-numeric-ascending", "name": "order", "index": 4, "label": "الترتيب"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 5, "label": "مفعل"},
        ],
    },
]

INSTITUTE_SCREENS = [
    {
        "route": "institutes-fields",
        "component": "InstituteFieldsView",
        "name_ar": "المجالات المهنية والتقنية",
        "name_en": "Institute Fields",
        "icon": "shape-outline",
        "view": "InstituteFieldMVS",
        "main_model": "InstituteField",
        "order": 1,
        "fields": [
            {"icon": "abjad-arabic", "name": "name_ar", "index": 1, "label": "اسم المجال (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 2, "label": "اسم المجال (إنجليزي)"},
            {"icon": "barcode", "name": "field_code", "index": 3, "label": "كود المجال", "required": True},
            {"icon": "text", "name": "description", "index": 4, "label": "وصف المجال"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 5, "label": "نشط"},
        ],
    },
    {
        "route": "institutes-education-systems",
        "component": "InstituteEducationSystemsView",
        "name_ar": "أنظمة التعليم والتدريب",
        "name_en": "Institute Education Systems",
        "icon": "cogs",
        "view": "InstituteEducationSystemMVS",
        "main_model": "InstituteEducationSystem",
        "order": 2,
        "fields": [
            {"icon": "abjad-arabic", "name": "name_ar", "index": 1, "label": "اسم نظام التعليم (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 2, "label": "اسم نظام التعليم (إنجليزي)"},
            {"icon": "barcode", "name": "system_code", "index": 3, "label": "كود النظام", "required": True},
            {"icon": "format-list-bulleted-type", "name": "system_type", "index": 4, "label": "نوع نظام التعليم", "required": True},
            {"icon": "briefcase-outline", "name": "study_nature", "index": 5, "label": "طبيعة الدراسة (مهني / تقني / مشترك)", "required": True},
            {"icon": "certificate-outline", "name": "admission_qualification", "index": 6, "label": "المؤهل المطلوب للقبول"},
            {"icon": "clock-outline", "name": "duration_years", "index": 7, "label": "مدة الدراسة (بالسنوات)"},
            {"icon": "bank", "name": "has_ministerial_exam", "index": 8, "label": "خاضع للاختبار الوزاري النهائي"},
            {"icon": "calculator-variant-outline", "name": "grading_calculation_method", "index": 9, "label": "آلية احتساب النتائج والمعدلات"},
            {"icon": "text", "name": "description", "index": 10, "label": "الوصف والضوابط"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 11, "label": "نشط"},
        ],
    },
    {
        "route": "institutes-specializations",
        "component": "InstituteSpecializationsView",
        "name_ar": "التخصصات المهنية والتقنية",
        "name_en": "Institute Specializations",
        "icon": "school-outline",
        "view": "InstituteSpecializationMVS",
        "main_model": "InstituteSpecialization",
        "order": 3,
        "fields": [
            {"icon": "abjad-arabic", "name": "name_ar", "index": 1, "label": "اسم التخصص (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 2, "label": "اسم التخصص (إنجليزي)"},
            {"icon": "barcode", "name": "specialization_code", "index": 3, "label": "كود التخصص", "required": True},
            {"icon": "shape-outline", "name": "field", "index": 4, "label": "المجال المهني / التقني", "name_list": "InstituteField", "required": True},
            {"icon": "cogs", "name": "education_system", "index": 5, "label": "نظام التعليم", "name_list": "InstituteEducationSystem", "required": True},
            {"icon": "domain", "name": "organization", "index": 6, "label": "المعهد / المؤسسة التعليمية", "name_list": "Organization"},
            {"icon": "certificate-outline", "name": "required_qualification", "index": 7, "label": "المؤهل المطلوب للقبول"},
            {"icon": "routes", "name": "accepted_tracks", "index": 8, "label": "المسارات المقبولة (علمي / أدبي / إعدادي)"},
            {"icon": "stairs", "name": "number_of_levels", "index": 9, "label": "عدد المستويات الدراسية"},
            {"icon": "calendar-range", "name": "number_of_semesters_per_level", "index": 10, "label": "عدد الفصول في كل مستوى"},
            {"icon": "file-document-outline", "name": "admission_requirements", "index": 11, "label": "شروط ومتطلبات القبول"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 12, "label": "نشط"},
        ],
    },
    {
        "route": "institutes-curricula",
        "component": "InstituteCurriculaView",
        "name_ar": "الخطط الدراسية للمعاهد",
        "name_en": "Institute Curricula",
        "icon": "notebook-outline",
        "view": "InstituteCurriculumMVS",
        "main_model": "InstituteCurriculum",
        "order": 4,
        "fields": [
            {"icon": "abjad-arabic", "name": "name_ar", "index": 1, "label": "اسم الخطة الدراسية (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 2, "label": "اسم الخطة الدراسية (إنجليزي)"},
            {"icon": "barcode", "name": "version_code", "index": 3, "label": "رمز / إصدار الخطة", "required": True},
            {"icon": "school-outline", "name": "specialization", "index": 4, "label": "التخصص", "name_list": "InstituteSpecialization", "required": True},
            {"icon": "calendar-clock", "name": "academic_year", "index": 5, "label": "العام الدراسي للاعتماد / البداية", "name_list": "AcademicYear", "required": True},
            {"icon": "check-decagram-outline", "name": "is_approved", "index": 6, "label": "خطة معتمدة"},
            {"icon": "calendar-check", "name": "is_current", "index": 7, "label": "الخطة الحالية للتخصص"},
            {"icon": "counter", "name": "total_credit_hours", "index": 8, "label": "إجمالي الساعات المعتمدة"},
            {"icon": "note-text", "name": "note", "index": 9, "label": "ملاحظات الخطة"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 10, "label": "نشط"},
        ],
    },
    {
        "route": "institutes-levels",
        "component": "InstituteLevelsView",
        "name_ar": "المستويات الدراسية للمعاهد",
        "name_en": "Institute Levels",
        "icon": "stairs",
        "view": "InstituteLevelMVS",
        "main_model": "InstituteLevel",
        "order": 5,
        "fields": [
            {"icon": "abjad-arabic", "name": "name_ar", "index": 1, "label": "اسم المستوى (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 2, "label": "اسم المستوى (إنجليزي)"},
            {"icon": "sort-numeric-ascending", "name": "order", "index": 3, "label": "ترتيب المستوى"},
            {"icon": "note-text", "name": "note", "index": 4, "label": "ملاحظات"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 5, "label": "نشط"},
        ],
    },
    {
        "route": "institutes-semesters",
        "component": "InstituteSemestersView",
        "name_ar": "الفصول والفترات الدراسية",
        "name_en": "Institute Semesters",
        "icon": "calendar-range",
        "view": "InstituteSemesterMVS",
        "main_model": "InstituteSemester",
        "order": 6,
        "fields": [
            {"icon": "abjad-arabic", "name": "name_ar", "index": 1, "label": "اسم الفصل / الفترة (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 2, "label": "اسم الفصل / الفترة (إنجليزي)"},
            {"icon": "sort-numeric-ascending", "name": "order", "index": 3, "label": "ترتيب الفصل"},
            {"icon": "bank", "name": "semester_nature", "index": 4, "label": "طبيعة الفصل (اعتيادي / نهائي وزاري)", "required": True},
            {"icon": "calendar-check", "name": "is_current", "index": 5, "label": "الفصل الحالي"},
            {"icon": "note-text", "name": "note", "index": 6, "label": "ملاحظات"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 7, "label": "نشط"},
        ],
    },
    {
        "route": "institutes-subjects",
        "component": "InstituteSubjectsView",
        "name_ar": "المواد الدراسية للمعاهد",
        "name_en": "Institute Subjects",
        "icon": "book-open-page-variant",
        "view": "InstituteSubjectMVS",
        "main_model": "InstituteSubject",
        "order": 7,
        "fields": [
            {"icon": "abjad-arabic", "name": "name_ar", "index": 1, "label": "اسم المادة الدراسية (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 2, "label": "اسم المادة الدراسية (إنجليزي)"},
            {"icon": "barcode", "name": "subject_code", "index": 3, "label": "رمز / كود المادة", "required": True},
            {"icon": "shape-outline", "name": "field", "index": 4, "label": "المجال المهني / التقني", "name_list": "InstituteField"},
            {"icon": "file-tree", "name": "subject_type", "index": 5, "label": "نوع المادة (نظري / عملي / مشترك)", "required": True},
            {"icon": "bank", "name": "subject_entity", "index": 6, "label": "جهة تبعية المادة (وزارية / مؤسسية)", "required": True},
            {"icon": "tag-multiple-outline", "name": "academic_category", "index": 7, "label": "التصنيف الأكاديمي (تخصصية / مساعدة / عامة)", "required": True},
            {"icon": "book-clock", "name": "theoretical_hours", "index": 8, "label": "الساعات النظرية"},
            {"icon": "flask", "name": "practical_hours", "index": 9, "label": "الساعات العملية"},
            {"icon": "counter", "name": "credit_hours", "index": 10, "label": "الساعات المعتمدة"},
            {"icon": "text", "name": "description", "index": 11, "label": "وصف المادة ومفرداتها"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 12, "label": "نشط"},
        ],
    },
    {
        "route": "institutes-curriculum-subjects",
        "component": "InstituteCurriculumSubjectsView",
        "name_ar": "مقررات الخطط والفصول الدراسية",
        "name_en": "Curriculum Subjects",
        "icon": "book-cog",
        "view": "InstituteCurriculumSubjectMVS",
        "main_model": "InstituteCurriculumSubject",
        "order": 8,
        "fields": [
            {"icon": "notebook-outline", "name": "curriculum", "index": 1, "label": "الخطة الدراسية", "name_list": "InstituteCurriculum", "required": True},
            {"icon": "book-open-page-variant", "name": "subject", "index": 2, "label": "المادة الدراسية", "name_list": "InstituteSubject", "required": True},
            {"icon": "stairs", "name": "level", "index": 3, "label": "المستوى الدراسي", "name_list": "InstituteLevel", "required": True},
            {"icon": "calendar-range", "name": "semester", "index": 4, "label": "الفصل الدراسي", "name_list": "InstituteSemester", "required": True},
            {"icon": "bank", "name": "is_ministerial_exam", "index": 5, "label": "خاضعة للاختبار الوزاري النهائي"},
            {"icon": "domain", "name": "exam_entity", "index": 6, "label": "جهة عقد الاختبار (وزاري / مؤسسي)"},
            {"icon": "numeric-9-plus-box-outline", "name": "max_score", "index": 7, "label": "الدرجة العظمى"},
            {"icon": "numeric-1-box-outline", "name": "min_score", "index": 8, "label": "درجة النجاح (الصغرى)"},
            {"icon": "plus-box-outline", "name": "added_to_total", "index": 9, "label": "تدخل في احتساب المجموع والمعدل"},
            {"icon": "sort-numeric-ascending", "name": "order", "index": 10, "label": "ترتيب المادة في الخطة"},
            {"icon": "note-text", "name": "note", "index": 11, "label": "ملاحظات"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 12, "label": "نشط"},
        ],
    },
    {
        "route": "institutes-units",
        "component": "InstituteUnitsView",
        "name_ar": "وحدات المعاهد الدراسية",
        "name_en": "Institute Units",
        "icon": "folder-outline",
        "view": "InstituteUnitMVS",
        "main_model": "InstituteUnit",
        "order": 9,
        "fields": [
            {"icon": "book-open-page-variant", "name": "subject", "index": 1, "label": "المادة الدراسية للمعهد", "name_list": "InstituteSubject", "required": True},
            {"icon": "abjad-arabic", "name": "name_ar", "index": 2, "label": "اسم الوحدة (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 3, "label": "اسم الوحدة (إنجليزي)"},
            {"icon": "sort-numeric-ascending", "name": "order", "index": 4, "label": "ترتيب الوحدة"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 5, "label": "نشط"},
        ],
    },
    {
        "route": "institutes-lessons",
        "component": "InstituteLessonsView",
        "name_ar": "دروس وتدريبات المعاهد",
        "name_en": "Institute Lessons",
        "icon": "file-document-outline",
        "view": "InstituteLessonMVS",
        "main_model": "InstituteLesson",
        "order": 10,
        "fields": [
            {"icon": "folder-outline", "name": "unit", "index": 1, "label": "الوحدة الدراسية", "name_list": "InstituteUnit", "required": True},
            {"icon": "abjad-arabic", "name": "name_ar", "index": 2, "label": "اسم الدرس / التدريب (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 3, "label": "اسم الدرس / التدريب (إنجليزي)"},
            {"icon": "sort-numeric-ascending", "name": "order", "index": 4, "label": "ترتيب الدرس"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 5, "label": "نشط"},
        ],
    },
    {
        "route": "institutes-exam-periods",
        "component": "InstituteExamPeriodsView",
        "name_ar": "الفترات الامتحانية للمعاهد",
        "name_en": "Institute Exam Periods",
        "icon": "calendar-range",
        "view": "InstituteExamPeriodMVS",
        "main_model": "InstituteExamPeriod",
        "order": 11,
        "fields": [
            {"icon": "calendar-range", "name": "fk_semester", "index": 1, "label": "الفصل / الفترة التدريبية", "name_list": "InstituteSemester"},
            {"icon": "abjad-arabic", "name": "name_ar", "index": 2, "label": "اسم الفترة الامتحانية (عربي)", "required": True},
            {"icon": "alpha-e", "name": "name_en", "index": 3, "label": "اسم الفترة الامتحانية (إنجليزي)"},
            {"icon": "sort-numeric-ascending", "name": "order", "index": 4, "label": "ترتيب الفترة"},
            {"icon": "check-circle-outline", "name": "is_active", "index": 5, "label": "نشط"},
        ],
    },
]

# Note: omr-print-registry is intentionally assigned to System 3 (Exams & Printing)
OMR_SCREENS = [
    {"route": "omr-scoring-policy", "name_ar": "سياسات التصحيح واحتساب الدرجات", "name_en": "OMR Scoring Policies", "icon": "scale-balance", "order": 1, "component": "OMRScoringPolicyView"},
    {"route": "omr-exams", "name_ar": "استلام المظاريف للتصحيح", "name_en": "Envelope Intake for Grading", "icon": "file-document-edit-outline", "order": 2, "component": "OMRExamsView"},
    {"route": "omr-scan-archive", "name_ar": "مركز السحب والأرشفة", "name_en": "OMR Scan & Archive", "icon": "folder-sync-outline", "order": 3, "component": "OMRScanArchiveView", "view": "ScanArchiveMVS"},
    {"route": "omr-archive-grading", "name_ar": "التصحيح الآلي من الأرشيف", "name_en": "Archive OMR Grading", "icon": "checkbox-marked-circle-outline", "order": 4, "component": "OMRArchiveGradingView", "view": "ArchiveGradingMVS"},
    {"route": "omr-archive-review", "name_ar": "المراجعة والتدقيق البشري", "name_en": "Human Review & Audit", "icon": "account-check-outline", "order": 5, "component": "OMRArchiveReviewView", "view": "ArchiveReviewMVS"},
    {"route": "omr-human-review", "name_ar": "المراجعة والتدقيق (احتياط)", "name_en": "Human Review & Exceptions", "icon": "account-search-outline", "order": 15, "component": "OMRHumanReviewView"},
    {"route": "omr-submissions", "name_ar": "سجل أوراق الإجابة", "name_en": "Answer Sheets Registry", "icon": "file-document-check-outline", "order": 6, "component": "OMRSubmissionsView"},
    {"route": "omr-gradebook", "name_ar": "كشف الدرجات والرصد", "name_en": "Gradebook & Control Export", "icon": "book-education-outline", "order": 7, "component": "OMRGradebookView"},
    {"route": "omr-templates", "name_ar": "مكتبة القوالب المعيارية", "name_en": "OMR Templates Library", "icon": "card-text-outline", "order": 8, "component": "OMRTemplatesView"},
    {"route": "omr-verification", "name_ar": "التحقق الهندسي والجودة", "name_en": "OMR Quality Verification", "icon": "shield-check-outline", "order": 9, "component": "OMRVerificationView"},
    {"route": "omr-telemetry", "name_ar": "مراقبة الأداء والعتاد والذكاء", "name_en": "OMR Performance Telemetry", "icon": "speedometer", "order": 10, "component": "OMRTelemetryMonitor", "view": "OMRScannerLabMVS"},
    {"route": "omr-scanner-lab", "name_ar": "مختبر المسح التجريبي", "name_en": "OMR Scanner Lab Sandbox", "icon": "flask-outline", "order": 11, "component": "OMRScannerLabView", "screen_type": 2},
    {"route": "omr-model-arena", "name_ar": "مختبر مقارنة نماذج الذكاء", "name_en": "OMR AI Model Arena", "icon": "scale-balance", "order": 12, "component": "OMRModelArenaView", "screen_type": 2},
    {"route": "omr-external-calibrator", "name_ar": "معايرة أوراق الوزارة الخارجية", "name_en": "External Sheet Calibrator", "icon": "tune-variant", "order": 13, "component": "ExternalSheetCalibratorPanel", "view": "OMRTemplatesMVS", "screen_type": 2},
    {"route": "omr-full-extraction", "name_ar": "محرك الاستخراج والتكامل المباشر", "name_en": "OMR Full Extraction", "icon": "api", "order": 14, "component": "OMRFullExtractionView", "screen_type": 2},
    {"route": "omr-scanner", "name_ar": "المسح والتصحيح (احتياط)", "name_en": "OMR Scanning Backup", "icon": "scanner", "order": 11, "component": "OMRScanningView", "screen_type": 1},
]

REPORT_SCREENS = [
    {"route": "reports-rejected-questions", "name_ar": "تقرير الأسئلة المرفوضة", "name_en": "Rejected Questions Report", "component": "RejectedQuestionsReportView", "icon": "close-octagon", "order": 1, "view": "RejectedQuestionsReportMVS"},
    {"route": "reports-exam-quality", "name_ar": "تقرير جودة الاختبار", "name_en": "Exam Quality Report", "component": "ExamPapersReportView", "icon": "file-certificate-outline", "order": 2, "view": "ExamPapersReportMVS"},
    {"route": "reports-authors", "name_ar": "تقرير أداء المؤلفين", "name_en": "Authors Performance Report", "component": "AuthorsReportView", "icon": "account-star-outline", "order": 3, "view": "AuthorsReportMVS"},
    {"route": "reports-curriculum", "name_ar": "تقرير التغطية الأكاديمية", "name_en": "Curriculum Coverage Report", "component": "CurriculumReportView", "icon": "book-open-page-variant-outline", "order": 4, "view": "CurriculumReportMVS"},
    {"route": "reports-bank-status", "name_ar": "تقرير حالة بنك الأسئلة", "name_en": "Bank Status Report", "component": "BankStatusReportView", "icon": "chart-box-outline", "order": 5, "view": "BankStatusReportMVS"},
    {"route": "reports-regional", "name_ar": "التقرير الإقليمي والجغرافي", "name_en": "Regional & Geographic Report", "component": "RegionalReportView", "icon": "map-legend", "order": 6, "view": "RegionalReportMVS"},
    {"route": "reports-questions-detail", "name_ar": "تقرير الأسئلة التفصيلي", "name_en": "Questions Detail Report", "component": "QuestionsDetailReportView", "icon": "file-document-outline", "order": 7, "view": "QuestionsDetailReportMVS"},
    {"route": "reports-exams-generated", "name_ar": "تقرير الاختبارات المولدة", "name_en": "Exams Generated Report", "component": "ExamsGeneratedReportView", "icon": "file-multiple-outline", "order": 8, "view": "ExamsGeneratedReportMVS"},
    {"route": "reports-exam-distribution", "name_ar": "تقرير توزيع وإرسال الاختبارات", "name_en": "Exam Distribution Report", "component": "ExamDistributionReportView", "icon": "truck-delivery", "order": 9, "view": "ExamDistributionReportMVS"},
    {"route": "reports-curriculum-exclusions", "name_ar": "تقرير المحذوفات من المنهج", "name_en": "Curriculum Exclusions Report", "component": "CurriculumExclusionsReportView", "icon": "book-cancel", "order": 10, "view": None},
    {"route": "reports-student-registrations", "name_ar": "تقرير تسجيلات الطلاب", "name_en": "Student Registrations Report", "component": "StudentRegistrationsReportView", "icon": "account-check", "order": 11, "view": None},
    {"route": "reports-students", "name_ar": "تقرير الطلاب", "name_en": "Students Report", "component": "StudentsReportView", "icon": "account-school", "order": 12, "view": None},
    {"route": "reports-omr-results", "name_ar": "تقرير نتائج التصحيح الآلي (OMR)", "name_en": "OMR Results Report", "component": "OMRResultsReportView", "icon": "checkbox-marked-circle-auto-outline", "order": 13, "view": None},
    {"route": "reports-omr-review", "name_ar": "تقرير أسئلة مراجعة التصحيح (OMR)", "name_en": "OMR Review Questions Report", "component": "OMRReviewQuestionsReportView", "icon": "file-eye", "order": 14, "view": None},
]


# ─────────────────────────────────────────────────────────────────────────────
# Safe DB & Permission Helpers
# ─────────────────────────────────────────────────────────────────────────────
def _safe_delete_screen_ids(screen_ids: list[int]) -> int:
    """Safely delete Screen rows and all FK-dependent permission/sync rows on the screen DB."""
    if not screen_ids:
        return 0
    db_alias = router.db_for_write(Screen) or "default"
    conn = connections[db_alias]
    deleted = 0
    with conn.cursor() as cur:
        existing_tables = set(conn.introspection.table_names(cur))

        if "screens_screenpermission" in existing_tables:
            cur.execute(
                "SELECT id FROM screens_screenpermission WHERE fk_screen_id = ANY(%s)",
                [screen_ids],
            )
            perm_ids = [r[0] for r in cur.fetchall()]
            if perm_ids:
                if "screens_groupscreenpermission" in existing_tables:
                    cur.execute(
                        "DELETE FROM screens_groupscreenpermission "
                        "WHERE fk_screen_permission_id = ANY(%s) OR fk_related_for_screen_permission_id = ANY(%s)",
                        [perm_ids, perm_ids],
                    )
                if "screens_userscreenpermission" in existing_tables:
                    cur.execute(
                        "DELETE FROM screens_userscreenpermission WHERE fk_screen_permission_id = ANY(%s)",
                        [perm_ids],
                    )
                if "screens_relatedscreenpermission" in existing_tables:
                    cur.execute(
                        "DELETE FROM screens_relatedscreenpermission "
                        "WHERE fk_screen_permission_id = ANY(%s) OR fk_related_permission_id = ANY(%s)",
                        [perm_ids, perm_ids],
                    )
                cur.execute(
                    "DELETE FROM screens_screenpermission WHERE id = ANY(%s)",
                    [perm_ids],
                )

        for tbl in (
            "screens_screensystemuser",
            "screens_screensystemgroup",
            "screens_usertypescreens",
            "gate_sync_syncscreen",
        ):
            if tbl in existing_tables:
                cur.execute(f'DELETE FROM "{tbl}" WHERE fk_screen_id = ANY(%s)', [screen_ids])

        if "screens_screen" in existing_tables:
            cur.execute(
                "UPDATE screens_screen SET fk_parent_screen_id = NULL WHERE fk_parent_screen_id = ANY(%s)",
                [screen_ids],
            )
            cur.execute("DELETE FROM screens_screen WHERE id = ANY(%s)", [screen_ids])
            deleted = cur.rowcount

    return deleted


def _copy_permissions(ref_screen: Screen | None, target_screen: Screen) -> None:
    """Copy ScreenPermission & GroupScreenPermission from ref_screen to target_screen idempotently."""
    try:
        ScreenPermission = apps.get_model("screens", "ScreenPermission")
        GroupScreenPermission = apps.get_model("screens", "GroupScreenPermission")
    except Exception:
        return

    ref_perms = list(ScreenPermission.objects.filter(fk_screen=ref_screen)) if ref_screen else []
    if ref_perms:
        for rp in ref_perms:
            new_perm, _ = ScreenPermission.objects.get_or_create(
                fk_screen=target_screen,
                operation_type=rp.operation_type,
            )
            for gp in GroupScreenPermission.objects.filter(fk_screen_permission=rp):
                GroupScreenPermission.objects.get_or_create(
                    group_id=gp.group_id,
                    fk_screen_permission=new_perm,
                    defaults={"is_related": gp.is_related},
                )
        return

    group_ids = list(GroupScreenPermission.objects.values_list("group_id", flat=True).distinct()) or [1]
    perm, _ = ScreenPermission.objects.get_or_create(fk_screen=target_screen, operation_type=1)
    for gid in group_ids:
        GroupScreenPermission.objects.get_or_create(
            group_id=gid,
            fk_screen_permission=perm,
            defaults={"is_related": False},
        )


def _ensure_folder(
    *,
    folder_id: int | None,
    name_ar: str,
    name_en: str,
    icon: str,
    order: int,
    system_id: int = 8,
    company_level: int = 20,
    main_system: str = "access-login-role-unified-educational-platform",
    for_roles: dict | None = None,
) -> Screen:
    folder = (
        Screen.objects.filter(screen_type=3, name_ar=name_ar, is_deleted=False).exclude(id=85).first()
        or Screen.objects.filter(screen_type=3, name_en=name_en, is_deleted=False).exclude(id=85).first()
    )
    if folder is None and folder_id is not None:
        candidate = Screen.objects.filter(id=folder_id, is_deleted=False).first()
        if candidate and candidate.screen_type == 3:
            folder = candidate

    if folder is not None and _SKIP_EXISTING:
        return folder

    if folder is None:
        folder = Screen(name_ar=name_ar, screen_type=3)

    folder.name_ar = name_ar
    folder.name_en = name_en
    folder.icon = icon
    folder.route = None
    folder.component = None
    folder.path = None
    folder.fk_parent_screen = None
    folder.screen_type = 3
    folder.type_of_screen = None
    folder.type_of_main_system = main_system
    folder.company_level = company_level
    folder.is_active = True
    folder.is_deleted = False
    folder.is_report = False
    folder.fk_default_system_id = system_id
    folder.order_in_default_system = order

    roles = {
        "for_admin": True,
        "for_ministry": True,
        "for_college": True,
        "for_company": True,
        "for_governorate": True,
        "for_directorate": True,
        "for_region": True,
    }
    if for_roles:
        roles.update(for_roles)
    for k, v in roles.items():
        if hasattr(folder, k):
            setattr(folder, k, v)

    db_alias = router.db_for_write(Screen)
    try:
        with transaction.atomic(using=db_alias):
            folder.save()
    except (IntegrityError, ValidationError) as exc:
        existing = (
            Screen.objects.filter(screen_type=3, name_ar=name_ar, is_deleted=False).first()
            or Screen.objects.filter(screen_type=3, name_en=name_en, is_deleted=False).first()
            or (Screen.objects.filter(id=folder_id, is_deleted=False).first() if folder_id is not None else None)
        )
        if existing is not None:
            print(f"  [SKIP existing folder] '{name_ar}' (id={existing.id}): {exc}")
            return existing
        raise
    return folder


def _find_existing_screen(
    *,
    route: str,
    component: str,
    name_ar: str,
    name_en: str,
    parent_screen: Screen | None,
    screen_id: int | None,
    view: str | None,
) -> Screen | None:
    """Find an existing non-deleted Screen by any of Screen's unique keys."""
    if route:
        found = Screen.objects.filter(route=route, is_deleted=False).order_by("id").first()
        if found:
            return found
    if component:
        found = Screen.objects.filter(component=component, is_deleted=False).order_by("id").first()
        if found:
            return found
    if view:
        found = Screen.objects.filter(view=view, is_deleted=False).order_by("id").first()
        if found:
            return found
    if name_ar:
        found = Screen.objects.filter(
            fk_parent_screen=parent_screen, name_ar=name_ar, is_deleted=False
        ).order_by("id").first()
        if found:
            return found
    if name_en:
        found = Screen.objects.filter(
            fk_parent_screen=parent_screen, name_en=name_en, is_deleted=False
        ).order_by("id").first()
        if found:
            return found
    if screen_id is not None:
        candidate = Screen.objects.filter(id=screen_id, is_deleted=False).first()
        if candidate and (
            candidate.route in (None, "", route)
            or candidate.component in (None, "", component)
        ):
            return candidate
    return None


def _upsert_screen(
    *,
    route: str,
    component: str,
    name_ar: str,
    name_en: str,
    icon: str,
    system_id: int,
    order: int,
    screen_id: int | None = None,
    parent_screen: Screen | None = None,
    screen_type: int = 1,
    type_of_screen: int = 3,
    company_level: int = 20,
    is_report: bool = False,
    view: str | None = None,
    json_fields: dict | None = None,
    for_roles: dict | None = None,
    ref_screen: Screen | None = None,
) -> tuple[Screen, bool]:
    """Idempotently find by any unique key and upsert a Screen + permissions (skipping conflicts safely)."""
    screen = _find_existing_screen(
        route=route,
        component=component,
        name_ar=name_ar,
        name_en=name_en,
        parent_screen=parent_screen,
        screen_id=screen_id,
        view=view,
    )

    if screen is not None and _SKIP_EXISTING:
        _copy_permissions(ref_screen, screen)
        return screen, False

    created = screen is None
    if created:
        screen = Screen(route=route)

    # Guard against colliding with a different existing active Screen on any unique field
    exclude_pk = {"pk": screen.pk} if screen.pk else {}
    conflict = None
    if route:
        conflict = Screen.objects.filter(route=route, is_deleted=False).exclude(**exclude_pk).first()
    if conflict is None and view:
        conflict = Screen.objects.filter(view=view, is_deleted=False).exclude(**exclude_pk).first()
    if conflict is None and name_ar:
        conflict = Screen.objects.filter(
            fk_parent_screen=parent_screen, name_ar=name_ar, is_deleted=False
        ).exclude(**exclude_pk).first()
    if conflict is None and name_en:
        conflict = Screen.objects.filter(
            fk_parent_screen=parent_screen, name_en=name_en, is_deleted=False
        ).exclude(**exclude_pk).first()
    if conflict is None and component:
        conflict = Screen.objects.filter(
            fk_parent_screen=parent_screen, component=component, is_deleted=False
        ).exclude(**exclude_pk).first()

    if conflict is not None:
        print(f"  [SKIP existing screen] route='{route}' / '{name_ar}' already exists as id={conflict.id}")
        _copy_permissions(ref_screen, conflict)
        return conflict, False

    screen.route = route
    screen.path = route
    screen.component = component
    screen.name_ar = name_ar
    screen.name_en = name_en
    if hasattr(screen, "name"):
        screen.name = name_ar
    screen.icon = icon
    screen.fk_default_system_id = system_id
    screen.order_in_default_system = order
    screen.fk_parent_screen = parent_screen
    screen.screen_type = screen_type
    screen.type_of_screen = type_of_screen
    screen.type_of_main_system = "access-login-role-unified-educational-platform"
    screen.company_level = company_level
    screen.is_active = True
    screen.is_deleted = False
    screen.is_report = is_report
    if view is not None:
        screen.view = view
    if json_fields is not None:
        screen.json_fields = json_fields
        if hasattr(screen, "main_model") and "main_model" in json_fields:
            screen.main_model = json_fields["main_model"]

    roles = {
        "for_admin": True,
        "for_ministry": True,
        "for_governorate": True,
        "for_directorate": True,
        "for_region": False,
        "for_college": True,
        "for_company": True,
    }
    if for_roles:
        roles.update(for_roles)
    for k, v in roles.items():
        if hasattr(screen, k):
            setattr(screen, k, v)

    db_alias = router.db_for_write(Screen)
    try:
        with transaction.atomic(using=db_alias):
            screen.save()
    except (IntegrityError, ValidationError) as exc:
        print(f"  [SKIP existing screen] route='{route}' / '{name_ar}': {exc}")
        existing = _find_existing_screen(
            route=route,
            component=component,
            name_ar=name_ar,
            name_en=name_en,
            parent_screen=parent_screen,
            screen_id=screen_id,
            view=view,
        )
        if existing is not None:
            _copy_permissions(ref_screen, existing)
            return existing, False
        return screen, False

    _copy_permissions(ref_screen, screen)
    return screen, created


# ─────────────────────────────────────────────────────────────────────────────
# Stage Implementations
# ─────────────────────────────────────────────────────────────────────────────
def _sync_academic_screens() -> None:
    """Stage 1: System 8 — Folders + Common + Schools + Universities + Institutes."""
    common_folder = _ensure_folder(
        folder_id=None,
        name_ar="التهيئة العامة المشتركة",
        name_en="Common Academic Setup",
        icon="tune-vertical",
        order=1,
        company_level=20,
    )
    school_folder = _ensure_folder(
        folder_id=71,
        name_ar="تهيئة المدارس",
        name_en="Schools Setup",
        icon="school",
        order=2,
        company_level=20,
        for_roles={"for_college": False},
    )
    _copy_permissions(school_folder, common_folder)

    univ_folder = _ensure_folder(
        folder_id=72,
        name_ar="تهيئة الجامعات",
        name_en="Universities Setup",
        icon="domain",
        order=3,
        company_level=50,
        main_system="access-login-role-university-management-system",
        for_roles={"for_college": True},
    )
    inst_folder = _ensure_folder(
        folder_id=73,
        name_ar="تهيئة المعاهد",
        name_en="Institutes Setup",
        icon="domain",
        order=4,
        company_level=30,
        for_roles={"for_college": True},
    )
    _ensure_folder(
        folder_id=70,
        name_ar="الهيكل الجغرافي والإقليمي",
        name_en="Geographical Hierarchy",
        icon="earth",
        order=5,
        company_level=20,
    )
    from academic.services.report_config_screens_seed import sync_report_config_screens
    sync_report_config_screens()

    ref_school = Screen.objects.filter(id=41, is_deleted=False).first() or school_folder

    for cfg in COMMON_ACADEMIC_SCREENS:
        _upsert_screen(
            screen_id=cfg.get("id"),
            route=cfg["route"],
            component=cfg["component"],
            name_ar=cfg["name_ar"],
            name_en=cfg["name_en"],
            icon=cfg["icon"],
            system_id=8,
            order=cfg["order"],
            parent_screen=common_folder,
            view=cfg["view"],
            json_fields={"fields": cfg["fields"], "main_model": cfg["main_model"]},
            for_roles={"for_college": True, "for_region": True},
            ref_screen=school_folder,
        )

    for cfg in SCHOOL_SCREENS:
        _upsert_screen(
            screen_id=cfg.get("id"),
            route=cfg["route"],
            component=cfg["component"],
            name_ar=cfg["name_ar"],
            name_en=cfg["name_en"],
            icon=cfg["icon"],
            system_id=8,
            order=cfg["order"],
            parent_screen=school_folder,
            view=cfg["view"],
            json_fields={"fields": cfg["fields"], "main_model": cfg["main_model"]},
            for_roles={"for_college": False},
            ref_screen=ref_school,
        )

    for cfg in UNIVERSITY_SCREENS:
        _upsert_screen(
            screen_id=cfg.get("id"),
            route=cfg["route"],
            component=cfg["component"],
            name_ar=cfg["name_ar"],
            name_en=cfg["name_en"],
            icon=cfg["icon"],
            system_id=8,
            order=cfg["order"],
            parent_screen=univ_folder,
            company_level=50,
            view=cfg["view"],
            json_fields={"fields": cfg["fields"], "main_model": cfg["main_model"]},
            for_roles={"for_college": True},
            ref_screen=univ_folder,
        )

    for cfg in INSTITUTE_SCREENS:
        _upsert_screen(
            route=cfg["route"],
            component=cfg["component"],
            name_ar=cfg["name_ar"],
            name_en=cfg["name_en"],
            icon=cfg["icon"],
            system_id=8,
            order=cfg["order"],
            parent_screen=inst_folder,
            company_level=30,
            view=cfg["view"],
            json_fields={"fields": cfg["fields"], "main_model": cfg["main_model"]},
            for_roles={"for_college": True},
            ref_screen=inst_folder,
        )

    # Strip legacy "(م)" / "(ج)" prefixes from any screen name
    for sc in Screen.objects.filter(is_deleted=False):
        changed = False
        for prefix in ("(م) ", "(م)", "(ج) ", "(ج)"):
            if sc.name_ar and sc.name_ar.startswith(prefix):
                sc.name_ar = sc.name_ar[len(prefix):].strip()
                changed = True
            if hasattr(sc, "name") and sc.name and sc.name.startswith(prefix):
                sc.name = sc.name[len(prefix):].strip()
                changed = True
        if changed:
            sc.save()


def _sync_omr_screens() -> None:
    """Stage 2: System 4 — OMR Engine screens (including External Calibrator & Telemetry)."""
    omr_sys, _ = System.objects.get_or_create(
        id=4,
        defaults={"name_ar": "التصحيح الالي", "name_en": "OMR Engine", "is_main": True, "is_deleted": False, "order": 5},
    )
    omr_sys.name_ar = "التصحيح الالي"
    omr_sys.is_main = True
    omr_sys.is_deleted = False
    omr_sys.save()

    ref_omr = Screen.objects.filter(route="omr-exams", is_deleted=False).first()
    for cfg in OMR_SCREENS:
        sc, _ = _upsert_screen(
            route=cfg["route"],
            component=cfg["component"],
            name_ar=cfg["name_ar"],
            name_en=cfg["name_en"],
            icon=cfg["icon"],
            system_id=4,
            order=cfg["order"],
            screen_type=cfg.get("screen_type", 1),
            view=cfg.get("view"),
            ref_screen=ref_omr,
        )
        if cfg["route"] == "omr-exams" and ref_omr is None:
            ref_omr = sc


def _sync_exam_screens() -> None:
    """Stage 3: System 3 — Exams, Printing, Ready Archive, Print Settings, Dispatch & Exclusions."""
    ref_exam = Screen.objects.filter(id=8, is_deleted=False).first() or Screen.objects.filter(
        route="exams-archive", is_deleted=False
    ).first()

    # Pin omr-print-registry under System 3 (Exam & Answer Sheet Printing)
    print_registry_screen, _ = _upsert_screen(
        screen_id=113, route="omr-print-registry", component="OMRPrintRegistryView",
        name_ar="طباعة أوراق الاختبار والإجابة", name_en="Exam & Answer Sheet Printing",
        icon="printer-pos-outline", system_id=3, order=9, ref_screen=ref_exam,
    )
    # Operation child screen (screen_type=2) under omr-print-registry
    _upsert_screen(
        route="omr-print-envelopes", component="OMRPrintEnvelopesView",
        name_ar="إدارة المظاريف والطباعة", name_en="Exam Envelopes & Printing",
        icon="package-variant-closed", system_id=3, order=1,
        parent_screen=print_registry_screen, screen_type=2, type_of_screen=3,
        view="ExamEnvelopeMVS", ref_screen=print_registry_screen,
    )
    _upsert_screen(
        route="ready-exams-archive", component="ReadyExamsArchiveView",
        name_ar="أرشيف وإدارة النماذج الجاهزة", name_en="Ready Exam Models Archive",
        icon="file-excel-box", system_id=3, order=6, view="ExamArchiveMVS", ref_screen=ref_exam,
    )
    _upsert_screen(
        route="exam-print-settings", component="ExamPrintSettingsView",
        name_ar="إعدادات الطباعة والمظاريف", name_en="Print & Envelopes Settings",
        icon="printer-settings", system_id=3, order=8, view="PrintSettingsProfileMVS", ref_screen=ref_exam,
    )
    _upsert_screen(
        route="exam-dispatch",
        component="ExamDispatchView",
        name_ar="توزيع وتصدير الاختبارات",
        name_en="Exam Distribution & Export",
        icon="send-clock-outline",
        system_id=3,
        order=7,
        view="ExamDistributionMVS",
        json_fields={
            "main_model": "ExamDistribution",
            "fields": [
                {"icon": "format-title", "name": "title", "index": 1, "label": "عنوان مهمة التوزيع", "required": True},
                {"icon": "file-document-outline", "name": "exam", "index": 2, "label": "الاختبار المعتمد", "required": True, "name_list": "Exam"},
                {"icon": "sitemap", "name": "target_level", "index": 3, "label": "مستوى الاستهداف الهرمي"},
                {"icon": "clock-start", "name": "dispatch_at", "index": 4, "label": "موعد إرسال الحزمة"},
                {"icon": "lock-open-outline", "name": "accessible_from", "index": 5, "label": "موعد إتاحة محتوى الأسئلة للطباعة"},
                {"icon": "timer-sand", "name": "exam_start_at", "index": 6, "label": "موعد بدء الامتحان الرسمي"},
                {"icon": "timer-off", "name": "exam_end_at", "index": 7, "label": "موعد انتهاء الامتحان وقفل التسليم"},
                {"icon": "printer", "name": "delivery_mode", "index": 8, "label": "نمط التسليم والتنفيذ"},
                {"icon": "shield-lock", "name": "is_encrypted", "index": 9, "label": "تشفير محتوى الأسئلة حتى موعد الإتاحة"},
                {"icon": "auto-fix", "name": "auto_unlock", "index": 10, "label": "فتح الأسئلة تلقائياً عند حلول الوقت"},
                {"icon": "check-circle-outline", "name": "status", "index": 11, "label": "حالة المهمة"},
                {"icon": "note-text", "name": "notes", "index": 12, "label": "ملاحظات وتعليمات للمدارس"},
            ],
        },
        for_roles={"for_college": False, "for_company": False},
        ref_screen=ref_exam,
    )
    _upsert_screen(
        route="curriculum-exclusions",
        component="CurriculumExclusionsView",
        name_ar="المحذوفات من المنهج",
        name_en="Curriculum Exclusions",
        icon="book-remove-outline",
        system_id=3,
        order=1,
        view="CurriculumExclusionMVS",
        json_fields={
            "main_model": "CurriculumExclusion",
            "fields": [
                {"icon": "calendar-range", "name": "academic_year", "index": 1, "label": "العام الدراسي", "required": True, "name_list": "AcademicYear"},
                {"icon": "domain", "name": "institution_type", "index": 2, "label": "نوع المؤسسة التعليمية", "required": True},
                {"icon": "book-open-outline", "name": "subject", "index": 3, "label": "المادة الدراسية", "name_list": "Subject"},
                {"icon": "format-list-bulleted", "name": "exclusion_type", "index": 4, "label": "نطاق الحذف (وحدة / درس)", "required": True},
                {"icon": "folder-table", "name": "unit", "index": 5, "label": "الوحدة المحذوفة", "name_list": "Unit"},
                {"icon": "file-document-outline", "name": "lesson", "index": 6, "label": "الدرس المحذوف", "name_list": "Lesson"},
                {"icon": "note-text", "name": "reason", "index": 7, "label": "قرار أو مبرر الحذف"},
                {"icon": "check-circle-outline", "name": "is_active", "index": 8, "label": "الحالة"},
            ],
        },
        for_roles={"for_company": False},
        ref_screen=ref_exam,
    )

    canonical_order = {
        "curriculum-exclusions": 1,
        "table-of-specifications": 2,
        "exams-create": 3,
        "exams-models": 4,
        "exams-archive": 5,
        "ready-exams-archive": 6,
        "exam-dispatch": 7,
        "exam-print-settings": 8,
        "omr-print-registry": 9,
    }
    for route, ord_val in canonical_order.items():
        Screen.objects.filter(route=route, is_deleted=False).update(
            fk_default_system_id=3,
            order_in_default_system=ord_val,
            is_active=True,
        )


def _sync_approval_workflow() -> None:
    """Stage 4: System 2 — Approval Workflows screen + default workflow seed if none exists."""
    ref_review = Screen.objects.filter(route="review-queue", is_deleted=False).first() or Screen.objects.filter(
        id=5, is_deleted=False
    ).first()
    _upsert_screen(
        route="approval-workflow-settings",
        component="ApprovalWorkflowSettingsView",
        name_ar="إعدادات مسارات الاعتماد والمحكّمين",
        name_en="Approval Workflows & Reviewers",
        icon="sitemap-outline",
        system_id=2,
        order=2,
        view="ApprovalWorkflowMVS",
        ref_screen=ref_review,
    )

    # Seed initial default workflow ONLY when no active workflow exists yet
    from bank.models.ApprovalWorkflow import QuestionApprovalStage, QuestionApprovalWorkflow
    from bank.models.Question import Question
    from bank.apis.ApprovalWorkflowMVS import grant_screen_access_to_user

    if not QuestionApprovalWorkflow.objects.filter(is_deleted=False).exists():
        User = get_user_model()
        eligible_qs = User.objects.filter(is_active=True, is_deleted=False).exclude(username__startswith="std_")
        if any(f.name == "student_profile" for f in User._meta.get_fields()):
            eligible_qs = eligible_qs.filter(student_profile__isnull=True)
        staff_users = list(eligible_qs.order_by("-is_superuser", "id")[:3])
        if staff_users:
            creator = staff_users[0]
            r1 = staff_users[1] if len(staff_users) > 1 else staff_users[0]
            r2 = staff_users[2] if len(staff_users) > 2 else staff_users[0]
            wf = QuestionApprovalWorkflow.objects.create(
                name="المسار الافتراضي لاعتماد أسئلة البنك",
                description="مسار الاعتماد التسلسلي الافتراضي لأسئلة بنك الأسئلة (قابل للتعديل وإضافة مراحل ومحكّمين).",
                institution_type="all",
                is_default=True,
                is_active=True,
                allow_self_review=False,
                created_by=creator,
            )
            st1 = QuestionApprovalStage.objects.create(
                workflow=wf,
                stage_order=1,
                name="المحكّم الأول (المراجعة العلمية واللغوية)",
                assigned_user=r1,
                require_checklist=False,
                can_edit_question=False,
                is_active=True,
            )
            QuestionApprovalStage.objects.create(
                workflow=wf,
                stage_order=2,
                name="المحكّم الثاني (الاعتماد النهائي)",
                assigned_user=r2,
                require_checklist=False,
                can_edit_question=False,
                is_active=True,
            )
            grant_screen_access_to_user(r1, ["review-queue"])
            grant_screen_access_to_user(r2, ["review-queue"])
            Question.objects.filter(
                source_origin=Question.SourceOriginChoices.BANK,
                status=Question.StatusChoices.PENDING,
                current_approval_stage__isnull=True,
                is_deleted=False,
            ).update(
                approval_workflow=wf,
                current_approval_stage=st1,
                current_stage_order=1,
                current_reviewer=r1,
            )


def _sync_report_screens() -> None:
    """Stage 5: System 5 — All 14 active Report screens."""
    rep_sys, _ = System.objects.get_or_create(
        id=5,
        defaults={"name_ar": "التقارير", "name_en": "Reports", "is_main": True, "is_deleted": False, "order": 6},
    )
    rep_sys.name_ar = "التقارير"
    rep_sys.name_en = "Reports"
    rep_sys.is_main = True
    rep_sys.is_deleted = False
    rep_sys.save()

    for cfg in REPORT_SCREENS:
        _upsert_screen(
            route=cfg["route"],
            component=cfg["component"],
            name_ar=cfg["name_ar"],
            name_en=cfg["name_en"],
            icon=cfg["icon"],
            system_id=5,
            order=cfg["order"],
            is_report=True,
            view=cfg.get("view"),
            ref_screen=None,
        )


def _sync_control_gate(skip_gate_sync: bool, server_url: str | None) -> str:
    """Stage 6: System 9 — Control Gate Sync screen + 29 Gate Sync factories."""
    System.objects.get_or_create(
        id=9,
        defaults={"name_ar": "المزامنة", "name_en": "sync", "is_main": True, "is_deleted": False, "order": 9},
    )
    sync_folder = Screen.objects.filter(id=44, screen_type=3, is_deleted=False).first()
    ref_sync = Screen.objects.filter(route="screen-sync", is_deleted=False).first()
    _upsert_screen(
        route="control-gate-sync",
        component="ControlGateSyncView",
        name_ar="المزامنة الشبكية المباشرة مع الكنترول",
        name_en="Control Gate Direct Sync",
        icon="sync-circle",
        system_id=9,
        order=2,
        parent_screen=sync_folder,
        view="ControlGateSyncMVS",
        ref_screen=ref_sync,
    )

    if skip_gate_sync:
        return "skipped (--skip-gate-sync)"

    cmd_kwargs = {}
    if server_url:
        cmd_kwargs["server_url"] = server_url
    call_command("setup_control_gate_sync", **cmd_kwargs)
    return "registered"


# ─────────────────────────────────────────────────────────────────────────────
# Django Management Command
# ─────────────────────────────────────────────────────────────────────────────
class Command(BaseCommand):
    help = (
        "Unified self-contained idempotent synchronizer for ALL platform screens, "
        "sidebar ordering, permissions, obsolete-screen cleanup, and Control Gate Sync."
    )

    def add_arguments(self, parser):
        parser.add_argument("--skip-gate-sync", action="store_true", help="Skip registering Control Gate Sync factories.")
        parser.add_argument("--server-url", type=str, default=None, help="Optional Control server base URL.")
        parser.add_argument("--skip-existing", action="store_true", help="Only create missing screens/folders.")

    def handle(self, *args, **options):
        global _SKIP_EXISTING
        _SKIP_EXISTING = bool(options.get("skip_existing"))
        self.stdout.write(self.style.MIGRATE_HEADING("Unified Platform Screens & Sync Bootstrapper (sync_all_screens)"))

        from academic.services.systems_screens_fixture_seed import load_systems_and_base_screens_from_json
        fx = load_systems_and_base_screens_from_json(skip_existing=_SKIP_EXISTING)
        self.stdout.write(f"[0/8] Systems & Base Screens JSON fixtures: {fx}")

        self.stdout.write("[1/8] Syncing Academic, Schools, Universities, Institutes & Common (System 8)...")
        _sync_academic_screens()

        self.stdout.write("[2/8] Syncing OMR Engine screens + External Calibrator & Telemetry (System 4)...")
        _sync_omr_screens()

        self.stdout.write("[3/8] Syncing Exams, Printing, Ready Archive, Dispatch & Exclusions (System 3)...")
        _sync_exam_screens()

        self.stdout.write("[4/8] Syncing Approval Workflow screen & default workflow (System 2)...")
        _sync_approval_workflow()

        self.stdout.write("[5/8] Syncing Reports screens (System 5)...")
        _sync_report_screens()

        self.stdout.write("[6/8] Syncing Results & Gradebook System (System 10 — 4 screens)...")
        from submissions.services.results_screens_seed import sync_results_screens
        sync_results_screens(_upsert_screen)

        self.stdout.write("[7/8] Syncing Control Gate Sync screen (System 9) & 29 Gate Sync factories...")
        gate_sync_msg = _sync_control_gate(
            skip_gate_sync=bool(options.get("skip_gate_sync")),
            server_url=options.get("server_url"),
        )

        self.stdout.write("[8/8] Cleaning obsolete screens, deduplicating routes & verifying permissions...")
        obsolete_ids = sorted(
            set(Screen.objects.filter(route__in=OBSOLETE_ROUTES).values_list("id", flat=True))
            | set(Screen.objects.filter(component__in=OBSOLETE_COMPONENTS).values_list("id", flat=True))
            | set(Screen.objects.filter(id__in=OBSOLETE_IDS).values_list("id", flat=True))
        )
        removed_obsolete = _safe_delete_screen_ids(obsolete_ids)

        by_route: dict[str, list[Screen]] = defaultdict(list)
        for sc in (
            Screen.objects.filter(is_deleted=False)
            .exclude(route__isnull=True)
            .exclude(route="")
            .order_by("id")
        ):
            by_route[sc.route.strip("/")].append(sc)

        dup_ids_to_remove: list[int] = []
        for route_key, rows in by_route.items():
            if len(rows) > 1:
                rows_sorted = sorted(rows, key=lambda r: (not r.is_active, r.id))
                keeper = rows_sorted[0]
                for extra in rows_sorted[1:]:
                    dup_ids_to_remove.append(extra.id)
                    self.stdout.write(
                        self.style.WARNING(
                            f"  Deduplicating route '{route_key}': keeping ID={keeper.id}, removing ID={extra.id}"
                        )
                    )
        removed_dups = _safe_delete_screen_ids(dup_ids_to_remove)

        # Guarantee every active screen (sidebar or operation) has at least Show permission
        granted_missing = 0
        try:
            ScreenPermission = apps.get_model("screens", "ScreenPermission")
            GroupScreenPermission = apps.get_model("screens", "GroupScreenPermission")
            group_ids = list(GroupScreenPermission.objects.values_list("group_id", flat=True).distinct()) or [1]
            screens_missing_perm = (
                Screen.objects.filter(is_deleted=False, is_active=True, screen_type__in=(1, 2))
                .exclude(id__in=ScreenPermission.objects.values_list("fk_screen_id", flat=True))
            )
            for sc in screens_missing_perm:
                perm, _ = ScreenPermission.objects.get_or_create(fk_screen=sc, operation_type=1)
                for gid in group_ids:
                    GroupScreenPermission.objects.get_or_create(
                        group_id=gid,
                        fk_screen_permission=perm,
                        defaults={"is_related": False},
                    )
                granted_missing += 1
        except Exception as exc:
            self.stderr.write(self.style.WARNING(f"  Permission repair skipped: {exc}"))

        # Final Verification Summary
        self.stdout.write("-" * 78)
        total_active = 0
        for sy in System.objects.filter(is_deleted=False).order_by("order", "id"):
            cnt = Screen.objects.filter(
                fk_default_system_id=sy.id, is_deleted=False, is_active=True
            ).count()
            total_active += cnt
            self.stdout.write(f"  System {sy.id:2d} | {cnt:2d} active screens | {sy.name_ar} ({sy.name_en})")

        route_seen = set()
        remaining_dups = 0
        for r in (
            Screen.objects.filter(is_deleted=False)
            .exclude(route__isnull=True)
            .exclude(route="")
            .values_list("route", flat=True)
        ):
            rk = r.strip("/")
            if rk in route_seen:
                remaining_dups += 1
            route_seen.add(rk)

        self.stdout.write("-" * 78)
        self.stdout.write(self.style.SUCCESS(
            f"DONE: {total_active} active screens | obsolete removed={removed_obsolete} | "
            f"duplicates removed={removed_dups} (remaining={remaining_dups}) | "
            f"permissions repaired={granted_missing} | gate_sync={gate_sync_msg}"
        ))
