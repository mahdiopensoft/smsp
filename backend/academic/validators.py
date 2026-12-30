"""Shared domain validation & normalization helpers for Academic models & serializers.

Single source of truth for Arabic/English text quality, code formats, phone numbers,
strict integer bounds, safe empty-string normalization, and file upload safety.
"""
from __future__ import annotations

from datetime import date
import os
import re
from typing import Any, Optional

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

ARABIC_DIGITS_TABLE = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
ARABIC_LETTER_RE = re.compile(r"[\u0621-\u064A\u0671-\u06D3]")
ARABIC_MARKS_RE = re.compile(r"[\u064B-\u0652\u0640]")
ARABIC_PERSON_NAME_RE = re.compile(r"^[\u0621-\u064A\u0671-\u06D3\s\-']+$")
ENGLISH_TEXT_RE = re.compile(r"^[A-Za-z0-9\s\-\_\.\,\'\"\(\)\/\&\+\:\;\!\?\#\%\@]+$")
ENGLISH_LETTER_RE = re.compile(r"[A-Za-z]")
CODE_FORMAT_RE = re.compile(r"^[A-Za-z0-9\-\_\.\/]+$")
PHONE_RE = re.compile(r"^\+?\d{7,15}$")
DIGITS_ONLY_RE = re.compile(r"^\d+$")
NAN_GARBAGE_VALUES = {"nan", "none", "null", "undefined"}


def normalize_digits(val: Any) -> str:
    """Convert Arabic-Indic & Persian digits to ASCII digits and strip whitespace."""
    if val is None:
        return ""
    return str(val).translate(ARABIC_DIGITS_TABLE).strip()


def normalize_optional_str(val: Any) -> Optional[str]:
    """Strip string values and turn empty/whitespace-only strings into None."""
    if val is None:
        return None
    s = str(val).strip()
    return s if s else None


def normalize_required_str(val: Any, label: str = "هذا الحقل") -> str:
    """Strip and require a non-empty string."""
    s = "" if val is None else str(val).strip()
    if not s:
        raise serializers.ValidationError(f"{label} مطلوب ولا يمكن أن يكون فارغاً.")
    return s


def validate_arabic_text(val: Any, *, label: str = "الاسم العربي", required: bool = True, min_arabic_chars: int = 2) -> Optional[str]:
    """Require valid Arabic text (at least `min_arabic_chars` Arabic letters, not digits/symbols only)."""
    s = "" if val is None else str(val).strip()
    if not s:
        if required:
            raise serializers.ValidationError(f"{label} مطلوب ولا يمكن أن يكون فارغاً.")
        return None
    if len(ARABIC_LETTER_RE.findall(s)) < min_arabic_chars:
        raise serializers.ValidationError(f"{label} يجب أن يحتوي على نص عربي صحيح (ليس أرقاماً أو رموزاً فقط).")
    return s


def validate_arabic_person_name(
    val: Any,
    *,
    label: str = "الاسم العربي",
    required: bool = True,
    min_words: int = 1,
) -> Optional[str]:
    """Validate an Arabic person name (letters/spaces/hyphens only, plus optional min word count)."""
    s = "" if val is None else re.sub(r"\s+", " ", str(val).strip())
    if not s:
        if required:
            raise serializers.ValidationError(f"{label} مطلوب ولا يمكن أن يكون فارغاً.")
        return None
    cleaned_for_check = ARABIC_MARKS_RE.sub("", s)
    if not ARABIC_PERSON_NAME_RE.match(cleaned_for_check):
        raise serializers.ValidationError(f"{label} يجب أن يحتوي على أحرف عربية فقط بدون أرقام أو رموز.")
    words = [w for w in cleaned_for_check.split(" ") if w]
    if min_words > 1 and len(words) < min_words:
        if min_words == 4:
            raise serializers.ValidationError(f"{label} يجب أن يكون رباعياً (4 كلمات عربية على الأقل).")
        raise serializers.ValidationError(f"{label} يجب أن يحتوي على {min_words} كلمات عربية على الأقل.")
    return s


def validate_english_text(val: Any, *, label: str = "الاسم الإنجليزي", required: bool = False) -> Optional[str]:
    """Validate English text (ASCII letters/safe punctuation, no Arabic letters, no 'nan' garbage)."""
    s = normalize_optional_str(val)
    if s is None:
        if required:
            raise serializers.ValidationError(f"{label} مطلوب ولا يمكن أن يكون فارغاً.")
        return None
    if s.lower() in NAN_GARBAGE_VALUES or s.lower().startswith("nan ("):
        raise serializers.ValidationError(f"قيمة {label} غير صالحة.")
    if ARABIC_LETTER_RE.search(s) or not ENGLISH_TEXT_RE.match(s) or not ENGLISH_LETTER_RE.search(s):
        raise serializers.ValidationError(f"{label} يجب أن يحتوي على أحرف إنجليزية صحيحة بدون أحرف عربية.")
    return s


def validate_code_format(val: Any, *, label: str = "الرمز", required: bool = False, max_length: int = 50) -> Optional[str]:
    """Validate identifier/code strings: ASCII digits/letters/`-`/`_`/`.`/`/`, no spaces."""
    s = normalize_digits(val) if val is not None else ""
    if not s:
        if required:
            raise serializers.ValidationError(f"{label} مطلوب ولا يمكن أن يكون فارغاً.")
        return None
    if len(s) > max_length:
        raise serializers.ValidationError(f"{label} يجب ألا يتجاوز {max_length} حرفاً.")
    if not CODE_FORMAT_RE.match(s):
        raise serializers.ValidationError(f"{label} يجب أن يحتوي على أحرف إنجليزية أو أرقام أو (- _ .) فقط بدون مسافات.")
    return s


def validate_phone_number(val: Any, *, label: str = "رقم الهاتف") -> Optional[str]:
    """Validate optional phone/home number (7..15 digits with optional leading `+`)."""
    raw = normalize_digits(val)
    if not raw:
        return None
    compact = re.sub(r"[\s\-()]", "", raw)
    if not PHONE_RE.match(compact):
        raise serializers.ValidationError(f"{label} غير صحيح؛ يجب أن يتكون من 7 إلى 15 رقماً فقط (مع إمكانية البداية بـ +).")
    return compact


def validate_strict_int(
    val: Any,
    *,
    label: str = "القيمة",
    min_value: Optional[int] = None,
    max_value: Optional[int] = None,
    allow_null: bool = True,
) -> Optional[int]:
    """Parse strictly as integer (rejecting booleans, floats like 10.5, and non-numeric strings)."""
    if val is None or (isinstance(val, str) and not val.strip()):
        if allow_null:
            return None
        raise serializers.ValidationError(f"{label} مطلوب.")
    if isinstance(val, bool):
        raise serializers.ValidationError(f"{label} يجب أن يكون رقماً صحيحاً.")
    if isinstance(val, float):
        if not val.is_integer():
            raise serializers.ValidationError(f"{label} يجب أن يكون عدداً صحيحاً بدون كسور.")
        num = int(val)
    elif isinstance(val, int):
        num = val
    else:
        s = normalize_digits(val)
        if not re.match(r"^-?\d+$", s):
            raise serializers.ValidationError(f"{label} يجب أن يكون عدداً صحيحاً بدون حروف أو كسور.")
        num = int(s)
    if min_value is not None and num < min_value:
        raise serializers.ValidationError(f"{label} يجب أن يكون {min_value} أو أكثر.")
    if max_value is not None and num > max_value:
        raise serializers.ValidationError(f"{label} يجب ألا يتجاوز {max_value}.")
    return num


def validate_numeric_order_str(
    val: Any,
    *,
    label: str = "الترتيب",
    min_value: int = 0,
    max_value: int = 9999,
) -> Optional[str]:
    """Validate CharField-backed numeric order (digits only within [min_value, max_value])."""
    s = normalize_digits(val)
    if not s:
        return None
    if not DIGITS_ONLY_RE.match(s):
        raise serializers.ValidationError(f"{label} يجب أن يكون رقماً صحيحاً بدون حروف أو رموز.")
    num = int(s)
    if num < min_value or num > max_value:
        raise serializers.ValidationError(f"{label} يجب أن يكون بين {min_value} و {max_value}.")
    return str(num)


def validate_note_length(val: Any, *, label: str = "الملاحظات", max_length: int = 250) -> Optional[str]:
    """Strip optional TextField note and enforce logical max_length (PostgreSQL TEXT has no limit)."""
    s = normalize_optional_str(val)
    if s is not None and len(s) > max_length:
        raise serializers.ValidationError(f"{label} يجب ألا تتجاوز {max_length} حرفاً.")
    return s


def validate_student_birthdate(val: Any) -> Optional[date]:
    """Ensure birthdate is not in the future and falls within a realistic student age range (4..85 years)."""
    if val is None or val == "":
        return None
    if isinstance(val, str):
        try:
            val = date.fromisoformat(val.strip()[:10])
        except ValueError:
            raise serializers.ValidationError("صيغة تاريخ الميلاد غير صحيحة (المطلوب YYYY-MM-DD).")
    today = date.today()
    if val > today:
        raise serializers.ValidationError("تاريخ الميلاد لا يمكن أن يكون في المستقبل.")
    age_years = (today - val).days / 365.25
    if age_years < 4 or age_years > 85:
        raise serializers.ValidationError("تاريخ الميلاد غير منطقي (يجب أن يكون عمر الطالب بين 4 و 85 سنة).")
    return val


def validate_uploaded_file(
    file_obj: Any,
    *,
    label: str = "الملف",
    max_mb: int = 5,
    allowed_exts: tuple[str, ...] = (".pdf", ".jpg", ".jpeg", ".png"),
) -> None:
    """Validate uploaded file byte size and extension cleanly."""
    if not file_obj or isinstance(file_obj, str):
        return
    size = getattr(file_obj, "size", None)
    if size is not None and size > max_mb * 1024 * 1024:
        raise serializers.ValidationError(f"حجم {label} يتجاوز الحد المسموح ({max_mb} ميجابايت).")
    name = str(getattr(file_obj, "name", "") or "")
    ext = os.path.splitext(name)[1].lower()
    if ext and ext not in allowed_exts:
        allowed_txt = " / ".join(e.lstrip(".").upper() for e in allowed_exts)
        raise serializers.ValidationError(f"امتداد {label} غير مدعوم؛ الامتدادات المسموحة: {allowed_txt}.")


def validate_django_numeric_order(val: Any) -> None:
    """Django model field validator for CharField numeric order (0..9999)."""
    if val is None or str(val).strip() == "":
        return
    s = normalize_digits(val)
    if not DIGITS_ONLY_RE.match(s) or not (0 <= int(s) <= 9999):
        raise DjangoValidationError("الترتيب يجب أن يكون رقماً صحيحاً بين 0 و 9999.")
