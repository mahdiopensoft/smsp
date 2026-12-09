from decimal import Decimal
from django.utils.translation import gettext_lazy as _
from .common_choices import BaseIntegerChoices, BaseTextChoices


class ClassPhaseChoice(BaseIntegerChoices):
    PRIMARY = 1, _('أساسي')
    PREPARATORY = 2, _('إعدادي')
    SECONDARY = 3, _('ثانوي')


# Backward compatibility alias
SchoolStageChoice = ClassPhaseChoice

STAGE_ENGLISH_LABELS = {
    ClassPhaseChoice.PRIMARY: 'Primary',
    ClassPhaseChoice.PREPARATORY: 'Preparatory',
    ClassPhaseChoice.SECONDARY: 'Secondary',
}

_STAGE_TEXT_MAP = {
    '1': ClassPhaseChoice.PRIMARY,
    'primary': ClassPhaseChoice.PRIMARY,
    'اساسي': ClassPhaseChoice.PRIMARY,
    'أساسي': ClassPhaseChoice.PRIMARY,
    'المرحلة الابتدائية': ClassPhaseChoice.PRIMARY,
    'ابتدائي': ClassPhaseChoice.PRIMARY,
    '2': ClassPhaseChoice.PREPARATORY,
    'preparatory': ClassPhaseChoice.PREPARATORY,
    'middle': ClassPhaseChoice.PREPARATORY,
    'اعدادي': ClassPhaseChoice.PREPARATORY,
    'إعدادي': ClassPhaseChoice.PREPARATORY,
    'المرحلة الإعدادية': ClassPhaseChoice.PREPARATORY,
    'المرحلة الإعدادية / المتوسطة': ClassPhaseChoice.PREPARATORY,
    'متوسط': ClassPhaseChoice.PREPARATORY,
    '3': ClassPhaseChoice.SECONDARY,
    'secondary': ClassPhaseChoice.SECONDARY,
    'high': ClassPhaseChoice.SECONDARY,
    'ثانوي': ClassPhaseChoice.SECONDARY,
    'المرحلة الثانوية': ClassPhaseChoice.SECONDARY,
}


def normalize_stage_value(raw):
    """Normalize an incoming int/str/name stage value into 1, 2, or 3 (or None)."""
    if raw is None or raw == '' or isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw if raw in ClassPhaseChoice.values else None
    text = str(raw).strip()
    if not text:
        return None
    if text.isdigit():
        num = int(text)
        return num if num in ClassPhaseChoice.values else None
    return _STAGE_TEXT_MAP.get(text.lower())


def get_stage_name(value):
    """Return Arabic label for a normalized stage/phase integer (1/2/3)."""
    val = normalize_stage_value(value)
    if val is None:
        return None
    return str(ClassPhaseChoice(val).label)


def get_stage_choices_payload():
    """Return standardized list of stage dicts matching Control ClassPhaseChoice."""
    return [
        {
            'id': int(item.value),
            'code': str(item.value),
            'order': int(item.value),
            'name': str(item.label),
            'name_ar': str(item.label),
            'name_en': STAGE_ENGLISH_LABELS.get(item.value, str(item.label)),
            'is_active': True,
        }
        for item in ClassPhaseChoice
    ]


def search_matching_stage_values(search_text):
    """Return stage integer values whose Arabic/English label matches search_text."""
    q = str(search_text or '').strip().lower()
    if not q:
        return []
    matches = []
    for item in get_stage_choices_payload():
        if q in item['name_ar'].lower() or q in item['name_en'].lower() or q == item['code']:
            matches.append(item['id'])
    return matches


class SchoolTermChoice(BaseIntegerChoices):
    FIRST_TERM = 1, _('الفصل الدراسي الأول')
    SECOND_TERM = 2, _('الفصل الدراسي الثاني')
    SUMMER_TERM = 3, _('الفصل الصيفي')


class SchoolSectionGenderChoice(BaseIntegerChoices):
    BOYS = 1, _('بنين')
    GIRLS = 2, _('بنات')
    MIXED = 3, _('مختلط')


class ClassTypeChoice(BaseIntegerChoices):
    REGULAR = 1, _('منتظم')
    SPECIAL = 2, _('مخصص')


SchoolLevelTypeChoice = ClassTypeChoice

_CLASS_TYPE_TEXT_MAP = {
    '1': ClassTypeChoice.REGULAR,
    'regular': ClassTypeChoice.REGULAR,
    'منتظم': ClassTypeChoice.REGULAR,
    'عادي': ClassTypeChoice.REGULAR,
    '2': ClassTypeChoice.SPECIAL,
    'special': ClassTypeChoice.SPECIAL,
    'مخصص': ClassTypeChoice.SPECIAL,
    'خاص': ClassTypeChoice.SPECIAL,
}


def normalize_class_type_value(raw):
    """Normalize an incoming int/str/name class type value into 1 or 2 (or None)."""
    if raw is None or raw == '' or isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw if raw in ClassTypeChoice.values else None
    text = str(raw).strip()
    if not text:
        return None
    if text.isdigit():
        num = int(text)
        return num if num in ClassTypeChoice.values else None
    return _CLASS_TYPE_TEXT_MAP.get(text.lower())


def get_class_type_name(value):
    """Return Arabic label for a normalized class type integer (1/2)."""
    val = normalize_class_type_value(value)
    if val is None:
        return None
    return str(ClassTypeChoice(val).label)


def search_matching_class_type_values(search_text):
    """Return ClassTypeChoice integer values whose Arabic/English label matches search_text."""
    q = str(search_text or '').strip().lower()
    if not q:
        return []
    candidates = [
        (int(ClassTypeChoice.REGULAR), 'منتظم', 'regular'),
        (int(ClassTypeChoice.SPECIAL), 'مخصص', 'special'),
    ]
    return [
        val
        for val, ar_label, en_label in candidates
        if q in ar_label or q in en_label or q == str(val)
    ]


class ExamPeriodChoice(BaseIntegerChoices):
    FIRST = 1, _('الفترة الأولى')
    SECOND = 2, _('الفترة الثانية')
    THIRD = 3, _('الفترة الثالثة')
    FOURTH = 4, _('الفترة الرابعة')
    FIFTH = 5, _('الفترة الخامسة')
    SIXTH = 6, _('الفترة السادسة')
    SEVENTH = 7, _('الفترة السابعة')
    EIGHTH = 8, _('الفترة الثامنة')


EXAM_PERIOD_ENGLISH_LABELS = {
    1: 'First Period',
    2: 'Second Period',
    3: 'Third Period',
    4: 'Fourth Period',
    5: 'Fifth Period',
    6: 'Sixth Period',
    7: 'Seventh Period',
    8: 'Eighth Period',
}


def normalize_exam_period_code(raw):
    """Normalize incoming period number/code into string digit '1'..'8' or cleaned code."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return str(raw)
    text = str(raw).strip()
    if not text:
        return None
    if text.isdigit():
        return str(int(text))
    return text[:50]


class StudentSubjectStatusChoice:
    REGULAR = Decimal('0.0')
    ABSENT = Decimal('0.1')
    CHEATING = Decimal('0.3')
    DEPRIVED = Decimal('0.4')
    EXEMPT = Decimal('0.5')
    WITHHELD = Decimal('0.8')
    APPROVED = Decimal('0.0')
    WRONG = Decimal('2.0')
    GIVE_AWAY = Decimal('3.0')
    PENDING_MERGE_REVIEW = Decimal('5.0')

    choices = (
        (REGULAR, _('منتظم (0.0)')),
        (ABSENT, _('غياب (0.1)')),
        (CHEATING, _('غش (0.3)')),
        (DEPRIVED, _('محروم (0.4)')),
        (EXEMPT, _('معفى (0.5)')),
        (WITHHELD, _('محجوب (0.8)')),
        (WRONG, _('تظلم (2.0)')),
        (GIVE_AWAY, _('متنازل (3.0)')),
        (PENDING_MERGE_REVIEW, _('قيد مراجعة الدمج (5.0)')),
    )
    CHOICES = choices

    BARRED_CODES = {CHEATING, DEPRIVED, EXEMPT}
    SPECIAL_CODES = {ABSENT, CHEATING, DEPRIVED, EXEMPT, WITHHELD}

    @classmethod
    def normalize(cls, value, default=None):
        def_val = cls.REGULAR if default is None else default
        if value is None or value == '':
            return def_val
        try:
            normalized = Decimal(str(value)).quantize(Decimal('0.1'))
            valid_codes = {code for code, _ in cls.choices}
            if normalized in valid_codes:
                return normalized
            # الكنترول كان يستخدم 1.0 سابقاً لحالة معتمد/منتظم قبل توحيدها إلى 0.0
            if normalized == Decimal('1.0'):
                return cls.REGULAR
            return def_val
        except Exception:
            return def_val


class InfractionTypeChoice(BaseIntegerChoices):
    CHEATING = 1, _('غش')
    DISTURBANCE = 2, _('إخلال بالنظام')
    LATE_ARRIVAL = 3, _('تأخر')
    LEAVING_EARLY = 4, _('خروج مبكر')
    PHONE_USE = 5, _('استخدام الهاتف')
    OTHER = 6, _('أخرى')
    IMPERSONATION = 7, _('انتحال شخصية')
    NOTEBOOK_DAMAGE = 8, _('تمزيق أو الهروب بالدفتر')
    ASSAULT = 9, _('اعتداء أو تهديد')
    LEAK = 10, _('تصوير أو تسريب الأسئلة')


class InfractionStatusChoice(BaseIntegerChoices):
    PENDING = 1, _('قيد المراجعة')
    APPROVED = 2, _('تمت الموافقة')
    REJECTED = 3, _('مرفوض')
    DECISION_ISSUED = 4, _('صدر بها قرار وزاري')


class InfractionSanctionTypeChoice(BaseIntegerChoices):
    DEPRIVATION_SUBJECT = 1, _('حرمان من مادة الامتحان (0.4)')
    DEDUCTION_MARKS = 2, _('خصم درجات من المادة')
    DEPRIVATION_ROUND = 3, _('إلغاء امتحان جميع مواد الدور الأول (0.4)')
    WARNING = 4, _('إنذار كتابي')
    TWO_YEARS_BAN = 5, _('حرمان لعامين دراسيين')
    CHEATING_SUBJECT = 6, _('غش في مادة الامتحان (0.3)')


class ApprovalStatusChoice(BaseTextChoices):
    PENDING = 'PENDING', _('قيد الانتظار')
    APPROVED = 'APPROVED', _('معتمد')
    REJECTED = 'REJECTED', _('مرفوض')
