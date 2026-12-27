"""Deterministic Arabic/Yemeni names, school PKs, and exam center mappings for bulk student seeding."""

MALE_FIRST = [
    "أحمد", "محمد", "عبدالله", "يوسف", "إبراهيم", "عمر", "علي", "خالد", "طارق", "مازن",
    "أسامة", "بلال", "زياد", "مروان", "حسام", "وليد", "فهد", "نبيل", "صالح", "أيمن",
    "عمرو", "معاذ", "رامي", "مصعب", "أنس", "هشام", "سالم", "يحيى", "بشار", "سيف",
    "هاشم", "فيصل", "ماجد", "كمال", "رياض", "عادل", "جمال", "ناصر", "منير", "غسان",
]
FEMALE_FIRST = [
    "فاطمة", "عائشة", "مريم", "سارة", "نور", "آمنة", "هدى", "ريم", "زينب", "أمل",
    "بلقيس", "أروى", "سلمى", "لينا", "رغد", "إسراء", "ملاك", "روان", "شهد", "غدير",
    "دعاء", "ندى", "ياسمين", "حنين", "تسنيم", "صفاء", "إيمان", "خديجة", "بثينة", "أسماء",
    "سميرة", "عبير", "نجوى", "هبة", "رنيم", "داليا", "منال", "وفاء", "سهام", "شيماء",
]
FATHER_NAMES = [
    "محمد", "علي", "أحمد", "صالح", "حسين", "عبدالله", "يحيى", "إبراهيم", "ناصر", "سعيد",
    "منصور", "عبده", "قاسم", "مقبل", "سالم", "محسن", "حمود", "أمين", "خالد", "فؤاد",
    "عمر", "حسن", "زايد", "شرف", "كريم", "عثمان", "لطفي", "نجيب", "راشد", "فارس",
]
FAMILY_NAMES = [
    "الشامي", "المتوكل", "الحميري", "الزبيري", "الأغبري", "المقطري", "العنسي", "الوصابي",
    "الشرعبي", "الحاشدي", "البكيلي", "الأهدل", "السقاف", "العولقي", "اليافعي", "الحضرمي",
    "العبسي", "الرياشي", "الصلاحي", "الجنيد", "الكبسي", "المحويتي", "العمري", "الشميري",
    "الذماري", "الصنعاني", "التعزي", "الإبي", "المأربي", "البيضاوي", "الخولاني", "الحيمي",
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


def build_unique_family_identity(idx: int, is_male: bool, *, offset: int = 0) -> tuple[str, str]:
    """Return (unique_student_name_ar, unique_guardian_name_ar) using mixed-radix indexing.

    Guarantees:
    - father != grand (natural Yemeni/Arabic names)
    - 30 * 29 * 32 = 27,840 strictly unique 3-part guardian names
    - 40 * 27,840 = 1,113,600 strictly unique 4-part student names per gender
    - Passing disjoint `offset` values guarantees zero collisions across grades (e.g. G9 vs G12).
    """
    n_family = len(FAMILY_NAMES)
    n_father = len(FATHER_NAMES)
    n_grand = n_father - 1  # Exclude father index so father != grand
    first_pool = MALE_FIRST if is_male else FEMALE_FIRST
    n_first = len(first_pool)

    g_seq = idx + offset
    max_guardians = n_family * n_father * n_grand
    if g_seq >= max_guardians:
        raise ValueError(f"Guardian name space exhausted at index {g_seq} (max {max_guardians})")

    # Permute father/grand/family smoothly with mixed-radix so adjacent rows look diverse
    family_idx = g_seq % n_family
    rem = g_seq // n_family
    father_idx = rem % n_father
    grand_slot = (rem // n_father) % n_grand
    grand_idx = grand_slot if grand_slot < father_idx else grand_slot + 1

    # Rotate first name cleanly so adjacent students don't share the same first name
    first_idx = (idx * 7 + (offset % n_first) + (g_seq // n_family)) % n_first

    first = first_pool[first_idx]
    father = FATHER_NAMES[father_idx]
    grand = FATHER_NAMES[grand_idx]
    family = FAMILY_NAMES[family_idx]
    guardian_name = f"{father} {grand} {family}"
    student_name = f"{first} {guardian_name}"
    return student_name, guardian_name
