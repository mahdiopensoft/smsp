"""Deterministic Arabic/Yemeni names, school PKs, and exam center mappings for bulk student seeding.

Scaled for national Yemen exams (500,000+ students across Grade 9 and Grade 12):
  - 80 male first names & 80 female first names
  - 80 father names & 100 Yemeni family/tribal surnames
  - 80 * 79 * 100 = 632,000 strictly unique 3-part guardian names (zero father==grand)
  - 80 * 632,000 = 50,560,000 strictly unique 4-part student names per gender
"""
from __future__ import annotations

MALE_FIRST = [
    "أحمد", "محمد", "عبدالله", "يوسف", "إبراهيم", "عمر", "علي", "خالد", "طارق", "مازن",
    "أسامة", "بلال", "زياد", "مروان", "حسام", "وليد", "فهد", "نبيل", "صالح", "أيمن",
    "عمرو", "معاذ", "رامي", "مصعب", "أنس", "هشام", "سالم", "يحيى", "بشار", "سيف",
    "هاشم", "فيصل", "ماجد", "كمال", "رياض", "عادل", "جمال", "ناصر", "منير", "غسان",
    "سليمان", "داود", "زكريا", "إسماعيل", "إسحاق", "يعقوب", "هارون", "موسى", "عيسى", "نوح",
    "حمزة", "عثمان", "طلحة", "الزبير", "سعد", "سعيد", "عبدالرحمن", "عبدالعزيز", "عبدالمجيد", "عبدالكريم",
    "عبداللطيف", "عبدالملك", "عبدالقادر", "عبدالوهاب", "أمين", "بدر", "توفيق", "جلال", "حامد", "رشاد",
    "سمير", "شادي", "صادق", "ضرار", "عماد", "فارس", "قيس", "لؤي", "معتز", "وائل",
]

FEMALE_FIRST = [
    "فاطمة", "عائشة", "مريم", "سارة", "نور", "آمنة", "هدى", "ريم", "زينب", "أمل",
    "بلقيس", "أروى", "سلمى", "لينا", "رغد", "إسراء", "ملاك", "روان", "شهد", "غدير",
    "دعاء", "ندى", "ياسمين", "حنين", "تسنيم", "صفاء", "إيمان", "خديجة", "بثينة", "أسماء",
    "سميرة", "عبير", "نجوى", "هبة", "رنيم", "داليا", "منال", "وفاء", "سهام", "شيماء",
    "آية", "بشرى", "تهاني", "جمانة", "حليمة", "خلود", "دانة", "راما", "زهراء", "سعاد",
    "شروق", "صبرية", "ضحى", "عفاف", "غادة", "فدوى", "كوثر", "لمياء", "مها", "نادية",
    "هاجر", "وداد", "يسرى", "أفراح", "انتصار", "ابتسام", "براءة", "تقوى", "جواهر", "حفصة",
    "رقية", "سندس", "شذى", "عبلة", "فريال", "لبنى", "منى", "نهى", "هند", "وصال",
]

FATHER_NAMES = [
    "محمد", "علي", "أحمد", "صالح", "حسين", "عبدالله", "يحيى", "إبراهيم", "ناصر", "سعيد",
    "منصور", "عبده", "قاسم", "مقبل", "سالم", "محسن", "حمود", "أمين", "خالد", "فؤاد",
    "عمر", "حسن", "زايد", "شرف", "كريم", "عثمان", "لطفي", "نجيب", "راشد", "فارس",
    "سليمان", "داود", "إسماعيل", "هاشم", "فيصل", "ماجد", "كمال", "عادل", "جمال", "منير",
    "غسان", "نبيل", "وليد", "طارق", "مازن", "أسامة", "بلال", "مروان", "حسام", "فهد",
    "أيمن", "معاذ", "رامي", "أنس", "هشام", "سيف", "بدر", "توفيق", "جلال", "حامد",
    "رشاد", "سمير", "صادق", "عماد", "قيس", "وائل", "سعد", "حمزة", "موسى", "عيسى",
    "عبدالرحمن", "عبدالعزيز", "عبدالمجيد", "عبدالكريم", "عبداللطيف", "عبدالملك", "عبدالقادر", "عبدالوهاب", "مرشد", "نعمان",
]

FAMILY_NAMES = [
    "الشامي", "المتوكل", "الحميري", "الزبيري", "الأغبري", "المقطري", "العنسي", "الوصابي",
    "الشرعبي", "الحاشدي", "البكيلي", "الأهدل", "السقاف", "العولقي", "اليافعي", "الحضرمي",
    "العبسي", "الرياشي", "الصلاحي", "الجنيد", "الكبسي", "المحويتي", "العمري", "الشميري",
    "الذماري", "الصنعاني", "التعزي", "الإبي", "المأربي", "البيضاوي", "الخولاني", "الحيمي",
    "العدني", "اللحجي", "الأبيني", "الشبواني", "المهري", "السقطري", "الحديدي", "الحجوري",
    "الصعدي", "العمراني", "الجوفي", "الضالعي", "الريمي", "الرداعي", "اليريمي", "العتقي",
    "المكلاوي", "السيئوني", "الشحري", "التريمي", "الغيلاني", "الكندي", "الكثيري", "القعيطي",
    "المحضار", "العمودي", "باعشن", "بامخرمة", "بافضل", "باعبود", "بارحيم", "باوزير",
    "الفضلي", "العبدلي", "الصباحي", "الحوشبي", "اليزيدي", "الكلدي", "اليهري", "المفلحي",
    "الموسائي", "الشعيبي", "الجحافي", "الحريري", "السالمي", "المرادي", "العبيدي", "الجدعاني",
    "الأرحبي", "الهمداني", "السنحاني", "الحارثي", "البهلولي", "النهمي", "البني مطري", "الحرازي",
    "المنصوري", "القرشي", "الهتاري", "الفقيه", "المسوري", "الشاوش", "الأكوع", "الارياني",
    "السماوي", "المقالح", "الدبعي", "الحداد",
]

GUARDIAN_JOBS = [
    "مهندس", "معلم", "طبيب", "تاجر", "موظف حكومي", "محاسب", "أعمال حرة", "محامٍ",
    "صيدلي", "فني كهرباء", "مزارع", "مقاول", "إداري", "مبرمج",
]

PHOTO_REL_PATH = "students/photos/student_default.png"

# Legacy 30-school / 12-center mappings preserved for backwards compatibility when national centers are not seeded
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
    - 80 * 79 * 100 = 632,000 strictly unique 3-part guardian names
    - 80 * 632,000 = 50,560,000 strictly unique 4-part student names per gender
    - Beyond 632,000 guardian slots, adds a 4th great-grandfather part (50M+ unique guardians)
    - Disjoint `offset` values guarantee zero collisions across grades (G9 offset=0, G12 offset=300000).
    """
    n_family = len(FAMILY_NAMES)
    n_father = len(FATHER_NAMES)
    n_grand = n_father - 1
    first_pool = MALE_FIRST if is_male else FEMALE_FIRST
    n_first = len(first_pool)

    g_seq = idx + offset
    max_3part = n_family * n_father * n_grand  # 632,000

    epoch = g_seq // max_3part
    within = g_seq % max_3part

    family_idx = within % n_family
    rem = within // n_family
    father_idx = rem % n_father
    grand_slot = (rem // n_father) % n_grand
    grand_idx = grand_slot if grand_slot < father_idx else grand_slot + 1

    first_idx = (idx * 7 + (offset % n_first) + (within // n_family) + epoch * 13) % n_first

    first = first_pool[first_idx]
    father = FATHER_NAMES[father_idx]
    grand = FATHER_NAMES[grand_idx]
    family = FAMILY_NAMES[family_idx]

    if epoch == 0:
        guardian_name = f"{father} {grand} {family}"
        student_name = f"{first} {father} {grand} {family}"
    else:
        great_idx = (grand_idx + epoch) % n_father
        if great_idx == grand_idx:
            great_idx = (great_idx + 1) % n_father
        great = FATHER_NAMES[great_idx]
        guardian_name = f"{father} {grand} {great} {family}"
        student_name = f"{first} {father} {grand} {great} {family}"
    return student_name, guardian_name
