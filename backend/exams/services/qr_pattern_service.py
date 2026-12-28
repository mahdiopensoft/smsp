"""OMR QR payload formatting driven by PrintSettingsProfile.omr_qr_pattern."""
from __future__ import annotations

import re

DEFAULT_OMR_QR_PATTERN = "{subject}P.{model}N{serial}"
SYSTEM_PIPE_QR_PATTERN = "{exam_code}|{model}|{seat}"
DETAILED_EXAM_QR_PATTERN = "EXAM_{exam_id}_VER_{model}_SEAT_{seat}"

_ALNUM_RE = re.compile(r"[^A-Za-z0-9]+")


def format_omr_qr_value(
    pattern: str | None,
    *,
    exam_id: int | str,
    exam_code: str,
    subject_code: int | str | None,
    model_code: str,
    model_sequence: int | str = 1,
    seat_number: str = "",
    secret_number: str = "",
) -> str:
    """Render an OMR QR code payload matching the configured PrintSettingsProfile pattern."""
    raw_pattern = str(pattern or "").strip() or DEFAULT_OMR_QR_PATTERN
    clean_seat = str(seat_number or "").strip()
    clean_secret = str(secret_number or "").strip()
    serial = clean_seat or clean_secret or "0"

    subj_digits = re.sub(r"\D+", "", str(subject_code or "")) or str(exam_id)
    clean_model = _ALNUM_RE.sub("", str(model_code or "")) or str(model_sequence or 1)
    clean_exam_code = str(exam_code or exam_id).strip()

    if raw_pattern == SYSTEM_PIPE_QR_PATTERN:
        return f"{clean_exam_code}|{model_code or 'A'}|{serial}"
    if raw_pattern == DETAILED_EXAM_QR_PATTERN:
        return f"EXAM_{exam_id}_VER_{clean_model}_SEAT_{serial}"
    if raw_pattern == DEFAULT_OMR_QR_PATTERN:
        return f"{subj_digits}P.{clean_model}N{serial}"

    tokens = {
        "subject": subj_digits,
        "model": clean_model,
        "serial": serial,
        "seat": serial,
        "secret": clean_secret or serial,
        "exam_code": clean_exam_code,
        "exam_id": str(exam_id),
    }
    rendered = raw_pattern
    for key, val in tokens.items():
        rendered = rendered.replace("{" + key + "}", val)
    return rendered
