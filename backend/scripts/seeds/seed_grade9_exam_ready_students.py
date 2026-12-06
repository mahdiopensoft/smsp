"""
توليد وتجهيز طلاب نشطين مع المراكز الامتحانية واللجان والقيود وأرقام الجلوس
(الصف التاسع - عام class_track_id=9، والثالث الثانوي - علمي class_track_id=13)،
بحيث يكونون جاهزين للاعتماد والتسكين في شاشة أرشيف وإدارة النماذج الجاهزة.
"""

import argparse
import os
import sys
from datetime import date

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.contrib.auth import get_user_model
from django.db import transaction

from OpenSoftCoreV41.common.models.Branch import Organization as BranchOrg
from OpenSoftCoreV41.common.models.Country import Country
from OpenSoftCoreV41.usermanager.models.UserType import UserType

from academic.models.common.AcademicYear import AcademicYear
from academic.models.common.Student import Student
from academic.models.schools.ExamCenter import ExamCenter
from academic.models.schools.ExamCommittee import ExamCommittee
from academic.models.schools.SchoolCenterDistribution import SchoolCenterDistribution
from academic.models.schools.SchoolClassTrack import SchoolClassTrack
from academic.models.schools.StudentEnrollment import StudentEnrollment
from academic.models.schools.StudentSeatAssignment import StudentSeatAssignment

User = get_user_model()

MALE_FIRST_NAMES = [
    "أحمد", "محمد", "إبراهيم", "أسامة", "عمر", "ياسر", "حمزة", "بلال",
    "زيد", "سيف", "طارق", "معاذ", "مروان", "هشام", "عبد الرحمن", "خالد",
    "علي", "يحيى", "صالح", "نايف", "عمار", "أنس", "حسام", "رامي", "مازن",
]

FEMALE_FIRST_NAMES = [
    "فاطمة", "مريم", "سارة", "ريم", "أسماء", "شهد", "هدى", "آلاء",
    "زينب", "رغد", "نور", "ملاك", "روان", "صفاء", "يسرى", "أروى",
    "بلقيس", "سمية", "خولة", "دعاء", "إيمان", "حنين", "سلمى", "غدير", "نجلاء",
]

FATHER_NAMES = [
    "علي", "عبد الله", "يحيى", "محمد", "صالح", "حسن", "خالد", "ناصر",
    "عادل", "طارق", "قائد", "عبد العزيز", "فيصل", "نبيل", "فؤاد",
]

GRANDFATHER_NAMES = [
    "حسن", "سعد", "مهدي", "قاسم", "إبراهيم", "عبد السلام", "سنان",
    "عبده", "سعيد", "منصور", "حميد", "حسين", "نعمان", "غالب",
]

SURNAMES = [
    "الشامي", "الحميري", "البركاني", "الصبري", "الحداد", "الموشكي",
    "الزبيري", "العلفي", "الأكوع", "المتوكل", "الآنسي", "الحيمي",
    "الوادعي", "الحاشدي", "الكبسي", "المقطري", "الشرعبي", "العنسي",
]


def _build_name(is_male, index):
    first = (MALE_FIRST_NAMES if is_male else FEMALE_FIRST_NAMES)[index % 25]
    father = FATHER_NAMES[(index * 3 + 1) % len(FATHER_NAMES)]
    grand = GRANDFATHER_NAMES[(index * 5 + 2) % len(GRANDFATHER_NAMES)]
    surname = SURNAMES[(index * 7 + 3) % len(SURNAMES)]
    return f"{first} {father} {grand} {surname}"


TRACK_PRESETS = {
    9: {
        "label": "الصف التاسع - عام",
        "acad_base": 2026090000,
        "seat_base": 90000,
        "secret_prefix": "SEC",
        "birth_year_base": 2010,
        "centers": [
            {
                "code": "EC-901",
                "name_ar": "مركز جمال عبد الناصر الامتحاني - التحرير",
                "host_org_id": 39,
                "committees": [
                    {"name": "لجنة 1", "org_id": 39, "count": 25, "gender_mode": "male"},
                    {"name": "لجنة 2", "org_id": 40, "count": 25, "gender_mode": "female"},
                ],
            },
            {
                "code": "EC-902",
                "name_ar": "مركز الكويت الامتحاني - معين",
                "host_org_id": 41,
                "committees": [
                    {"name": "لجنة 1", "org_id": 41, "count": 25, "gender_mode": "male"},
                    {"name": "لجنة 2", "org_id": 42, "count": 25, "gender_mode": "female"},
                ],
            },
            {
                "code": "EC-903",
                "name_ar": "مركز 26 سبتمبر الامتحاني - سنحان",
                "host_org_id": 51,
                "committees": [
                    {"name": "لجنة 1", "org_id": 51, "count": 20, "gender_mode": "mixed"},
                ],
            },
        ],
    },
    13: {
        "label": "الثالث الثانوي - علمي",
        "acad_base": 2026130000,
        "seat_base": 130000,
        "secret_prefix": "SEC13-",
        "birth_year_base": 2007,
        "centers": [
            {
                "code": "EC-1201",
                "name_ar": "مركز عبد الإله حميد الامتحاني - السبعين",
                "host_org_id": 44,
                "committees": [
                    {"name": "لجنة 1", "org_id": 44, "count": 25, "gender_mode": "male"},
                    {"name": "لجنة 2", "org_id": 46, "count": 25, "gender_mode": "male"},
                ],
            },
            {
                "code": "EC-1202",
                "name_ar": "مركز اليرموك الامتحاني - بني الحارث",
                "host_org_id": 49,
                "committees": [
                    {"name": "لجنة 1", "org_id": 49, "count": 25, "gender_mode": "mixed"},
                ],
            },
            {
                "code": "EC-1203",
                "name_ar": "مركز ناصر وزيد الموشكي الامتحاني - تعز",
                "host_org_id": 54,
                "committees": [
                    {"name": "لجنة 1", "org_id": 54, "count": 25, "gender_mode": "male"},
                    {"name": "لجنة 2", "org_id": 55, "count": 20, "gender_mode": "female"},
                ],
            },
        ],
    },
}


def seed_students_for_track(track_id=9):
    preset = TRACK_PRESETS.get(track_id)
    if not preset:
        raise ValueError(f"لا يوجد إعداد مسبق للمسار ID={track_id}.")

    print(f"🚀 بدء تجهيز بيانات طلاب ({preset['label']}) والمراكز الامتحانية...\n")

    class_track = SchoolClassTrack.objects.filter(id=track_id, is_deleted=False).first()
    if not class_track:
        raise RuntimeError(f"لم يتم العثور على مسار الصف ID={track_id} (SchoolClassTrack).")

    from exams.models.Exam import Exam
    matching_exam = Exam.objects.filter(class_track_id=track_id, is_deleted=False).order_by("-id").first()
    academic_year = (
        (matching_exam.year if matching_exam and matching_exam.year_id else None)
        or AcademicYear.objects.filter(is_current=True, is_deleted=False).first()
        or AcademicYear.objects.filter(is_deleted=False).order_by("-id").first()
    )
    if not academic_year:
        raise RuntimeError("لم يتم العثور على سنة دراسية نشطة (AcademicYear).")

    yemen = Country.objects.filter(id=1).first() or Country.objects.first()
    student_type = (
        UserType.objects.filter(name_en__iexact="student").first()
        or UserType.objects.filter(name_ar__icontains="طالب").first()
        or UserType.objects.first()
    )

    center_specs = preset["centers"]
    created_students = 0
    updated_students = 0
    global_idx = 0
    acad_base = preset["acad_base"]
    seat_base = preset["seat_base"]
    secret_prefix = preset["secret_prefix"]
    birth_year_base = preset["birth_year_base"]

    with transaction.atomic():
        for spec in center_specs:
            host_org = BranchOrg.objects.filter(id=spec["host_org_id"], is_deleted=False).first()
            if not host_org:
                raise RuntimeError(f"لم يتم العثور على المدرسة المستضيفة ID={spec['host_org_id']}.")

            exam_center, _ = ExamCenter.objects.update_or_create(
                code=spec["code"],
                academic_year=academic_year,
                is_deleted=False,
                defaults={
                    "name_ar": spec["name_ar"],
                    "organization": host_org,
                    "governorate_id": host_org.fk_governorate_id,
                    "directorate_id": host_org.fk_directorate_id,
                    "students_capacity": sum(c["count"] for c in spec["committees"]),
                    "committees_num": len(spec["committees"]),
                    "is_active": True,
                },
            )

            for comm_spec in spec["committees"]:
                school = BranchOrg.objects.filter(id=comm_spec["org_id"], is_deleted=False).first()
                if not school:
                    raise RuntimeError(f"لم يتم العثور على المدرسة ID={comm_spec['org_id']}.")

                committee, _ = ExamCommittee.objects.update_or_create(
                    exam_center=exam_center,
                    name=comm_spec["name"],
                    is_deleted=False,
                    defaults={
                        "academic_year": academic_year,
                        "num_students": comm_spec["count"],
                    },
                )

                SchoolCenterDistribution.objects.update_or_create(
                    academic_year=academic_year,
                    organization=school,
                    exam_center=exam_center,
                    is_deleted=False,
                    defaults={"students_count": comm_spec["count"]},
                )

                for i in range(comm_spec["count"]):
                    global_idx += 1
                    if comm_spec["gender_mode"] == "male":
                        is_male = True
                    elif comm_spec["gender_mode"] == "female":
                        is_male = False
                    else:
                        is_male = (i % 2 == 0)

                    gender = Student.GenderChoices.MALE if is_male else Student.GenderChoices.FEMALE
                    name_ar = _build_name(is_male, global_idx)
                    acad_num = acad_base + global_idx
                    seat_num = str(seat_base + global_idx)
                    secret_num = f"{secret_prefix}{global_idx:04d}"
                    username = f"std_{acad_num}"

                    user_defaults = {
                        "first_name": name_ar.split()[0],
                        "last_name": " ".join(name_ar.split()[1:]),
                        "is_active": True,
                    }
                    if student_type:
                        user_defaults["fk_user_type_id"] = student_type.id
                    user, _ = User.objects.get_or_create(username=username, defaults=user_defaults)

                    student, st_created = Student.objects.update_or_create(
                        academic_number=acad_num,
                        is_deleted=False,
                        defaults={
                            "user": user,
                            "name_ar": name_ar,
                            "name_en": f"Student {acad_num}",
                            "gender": gender,
                            "birthdate": date(birth_year_base + (global_idx % 2), 1 + (global_idx % 12), 1 + (global_idx % 28)),
                            "birth_place": school.fk_governorate.name_ar if school.fk_governorate else "صنعاء",
                            "address": school.name_ar,
                            "country": yemen,
                            "nationality": yemen,
                            "governorate_id": school.fk_governorate_id,
                            "directorate_id": school.fk_directorate_id,
                            "organization": school,
                            "exam_center": exam_center,
                            "class_track": class_track,
                            "is_active": True,
                            "is_deleted": False,
                        },
                    )
                    if st_created:
                        created_students += 1
                    else:
                        updated_students += 1

                    enrollment, _ = StudentEnrollment.objects.update_or_create(
                        student=student,
                        academic_year=academic_year,
                        is_deleted=False,
                        defaults={
                            "organization": school,
                            "class_track": class_track,
                            "status": True,
                        },
                    )

                    StudentSeatAssignment.objects.update_or_create(
                        enrollment=enrollment,
                        exam_round=StudentSeatAssignment.ExamRound.FIRST_ROUND,
                        is_retake=False,
                        is_deleted=False,
                        defaults={
                            "student": student,
                            "academic_year": academic_year,
                            "exam_center": exam_center,
                            "committee": committee,
                            "seat_number": seat_num,
                            "secret_number": secret_num,
                            "is_approved": True,
                        },
                    )

            print(
                f"  ✅ {exam_center.code} - {exam_center.name_ar}: "
                f"{sum(c['count'] for c in spec['committees'])} طالب في {len(spec['committees'])} لجان"
            )

    print(f"\n🎉 اكتمل التجهيز بنجاح: جدد={created_students}، محدّثون={updated_students}")
    print(f"📊 إجمالي طلاب الصف ({class_track.full_name}) النشطين: {Student.objects.filter(class_track=class_track, is_active=True, is_deleted=False).count()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed exam-ready students and centers by class track")
    parser.add_argument("--track", default="9", help="Class track ID (9, 13, or all)")
    args = parser.parse_args()
    if str(args.track).lower() == "all":
        for tid in sorted(TRACK_PRESETS):
            seed_students_for_track(tid)
    else:
        seed_students_for_track(int(args.track))
