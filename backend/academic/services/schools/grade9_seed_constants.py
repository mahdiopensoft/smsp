"""Deterministic Arabic names, school PKs, and exam center mappings for Grade 9 bulk seeding."""

MALE_FIRST = [
    "أحمد", "محمد", "عبدالله", "يوسف", "إبراهيم", "عمر", "علي", "خالد", "طارق", "مازن",
    "أسامة", "بلال", "زياد", "مروان", "حسام", "وليد", "فهد", "نبيل", "صالح", "أيمن",
    "عمرو", "معاذ", "رامي", "مصعب", "أنس", "هشام", "سالم", "يحيى", "بشار", "سيف",
]
FEMALE_FIRST = [
    "فاطمة", "عائشة", "مريم", "سارة", "نور", "آمنة", "هدى", "ريم", "زينب", "أمل",
    "بلقيس", "أروى", "سلمى", "لينا", "رغد", "إسراء", "ملاك", "روان", "شهد", "غدير",
    "دعاء", "ندى", "ياسمين", "حنين", "تسنيم", "صفاء", "إيمان", "خديجة", "بثينة", "أسماء",
]
FATHER_NAMES = [
    "محمد", "علي", "أحمد", "صالح", "حسين", "عبدالله", "يحيى", "إبراهيم", "ناصر", "سعيد",
    "منصور", "عبده", "قاسم", "مقبل", "سالم", "محسن", "حمود", "أمين", "خالد", "فؤاد",
]
FAMILY_NAMES = [
    "الشامي", "المتوكل", "الحميري", "الزبيري", "الأغبري", "المقطري", "العنسي", "الوصابي",
    "الشرعبي", "الحاشدي", "البكيلي", "الأهدل", "السقاف", "العولقي", "اليافعي", "الحضرمي",
    "العبسي", "الرياشي", "الصلاحي", "الجنيد", "الكبسي", "المحويتي", "العمري", "الشميري",
]
GUARDIAN_JOBS = ["مهندس", "معلم", "طبيب", "تاجر", "موظف حكومي", "محاسب", "أعمال حرة", "محامٍ"]
PHOTO_REL_PATH = "students/photos/student_default.png"
SCHOOL_PKS = [
    39, 40, 41, 42, 44, 45, 46, 47, 48, 49, 50,
    51, 52, 53,
    54, 55, 56, 57,
    58, 59, 60, 61,
    62, 63, 64, 65,
    66, 67, 68,
    69,
]
GIRLS_SCHOOL_PKS = {40, 42, 55, 60, 64, 67}
BOYS_SCHOOL_PKS = {39, 41, 44, 45, 46, 48, 49, 57, 58, 62, 63, 65, 66}
SCHOOL_TO_CENTER_CODE = {
    41: "701", 44: "704", 45: "704", 46: "705", 47: "705",
    40: "702", 42: "702", 39: "703", 48: "703", 49: "705", 50: "704", 69: "703",
    51: "706", 52: "706", 53: "706",
    54: "707", 56: "707", 57: "707", 55: "708",
    58: "709", 59: "709", 61: "709", 60: "710",
    62: "711", 63: "711", 64: "711", 65: "711",
    66: "712", 67: "712", 68: "712",
}


def ensure_grade9_references():
    """Ensure basic school references exist and return (islam_religion, estimates_list, sections)."""
    from django.core.management import CommandError
    from academic.models import Estimate, Religion, SchoolSection, StudentClassification

    religions = {}
    for code, ar, en in [("ISL", "مسلم", "Muslim"), ("OTH", "غير مسلم", "Non-Muslim")]:
        obj, _ = Religion.objects.update_or_create(
            name_ar=ar, defaults={"name_en": en, "code": code, "is_active": True, "is_deleted": False}
        )
        religions[code] = obj

    estimates = {}
    for ar, en, dmin, dmax in [
        ("ممتاز", "Excellent", 90, 100),
        ("جيد جداً", "Very Good", 80, 89),
        ("جيد", "Good", 65, 79),
        ("مقبول", "Acceptable", 50, 64),
        ("ضعيف", "Weak", 0, 49),
    ]:
        obj, _ = Estimate.objects.update_or_create(
            name_ar=ar, defaults={"name_en": en, "degree_min": dmin, "degree_max": dmax, "is_active": True, "is_deleted": False}
        )
        estimates[ar] = obj

    for name, color, desc in [
        ("منتظم", "#2563EB", "طالب منتظم في الدوام المدرسي"),
        ("متفوق", "#10B981", "طالب متفوق دراسياً"),
        ("ذوي الاحتياجات الخاصة", "#8B5CF6", "طالب من ذوي الاحتياجات الخاصة"),
    ]:
        StudentClassification.objects.update_or_create(
            name=name, defaults={"color": color, "description": desc, "is_active": True, "is_deleted": False}
        )

    sections = list(SchoolSection.objects.filter(is_deleted=False).order_by("order", "id"))
    if not sections:
        raise CommandError("No SchoolSection records found. Run seed_hierarchy_from_json first.")
    return religions["ISL"], list(estimates.values())[:4], sections
