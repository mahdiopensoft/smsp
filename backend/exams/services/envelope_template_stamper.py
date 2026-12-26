"""
Server-side template stamper for high-speed envelope Vector PDF generation.

Instead of forcing the browser to mount 110-500 full question-paper Vue
components (and upload megabytes of repeated question HTML), the frontend
renders ONE template per UNIQUE ExamVersion and sends a lightweight roster
JSON. This helper stamps each student's name, seat number, secret number,
watermark, photo, and QR code onto the matching version template in ~2ms.
"""
from __future__ import annotations

import html
import re
from typing import Any, Mapping, Sequence

SENTINEL_NAME = "__ENV_STUDENT_NAME__"
SENTINEL_SEAT = "__ENV_SEAT_NUMBER__"
SENTINEL_SECRET = "__ENV_SECRET_NUMBER__"
SENTINEL_WATERMARK = "__ENV_WATERMARK__"
SENTINEL_PHOTO_IMG = "__ENV_STUDENT_PHOTO__"
SENTINEL_QR_IMG = "__ENV_STUDENT_QR__"

_PHOTO_TAG_RE = re.compile(
    r'<img\b[^>]*src="__ENV_STUDENT_PHOTO__"[^>]*/?>',
    re.IGNORECASE,
)
_QR_TAG_RE = re.compile(
    r'<img\b[^>]*src="__ENV_STUDENT_QR__"[^>]*/?>',
    re.IGNORECASE,
)


def _safe_url(raw: str) -> str:
    val = str(raw or "").strip()
    if not val:
        return ""
    low = val.lower()
    if low.startswith(("http://", "https://", "/", "data:image/")):
        return html.escape(val, quote=True)
    return ""


def stamp_student_into_template(template_html: str, student: Mapping[str, Any]) -> str:
    """Stamp a single student's identity fields safely onto a version HTML template."""
    name = html.escape(str(student.get("student_name") or ""))
    seat = html.escape(str(student.get("seat_number") or ""))
    secret = html.escape(str(student.get("secret_number") or ""))
    watermark = html.escape(str(student.get("watermark") or student.get("seat_number") or ""))
    photo_url = _safe_url(str(student.get("student_photo") or ""))
    qr_url = _safe_url(str(student.get("qr_data_url") or ""))

    out = template_html
    out = out.replace(SENTINEL_NAME, name)
    out = out.replace(SENTINEL_SEAT, seat)
    out = out.replace(SENTINEL_SECRET, secret)
    out = out.replace(SENTINEL_WATERMARK, watermark)
    if len(str(student.get("watermark") or student.get("seat_number") or "")) <= 6:
        out = out.replace("paper-watermark-item wm-long", "paper-watermark-item")

    if photo_url:
        out = out.replace(SENTINEL_PHOTO_IMG, photo_url)
    else:
        out = _PHOTO_TAG_RE.sub('<div class="photo-placeholder">صورة شخصية</div>', out)

    if qr_url:
        out = out.replace(SENTINEL_QR_IMG, qr_url)
    else:
        out = _QR_TAG_RE.sub("", out)

    return out


def assemble_envelope_html_from_templates(
    templates: Mapping[str, str],
    roster: Sequence[Mapping[str, Any]],
    report_start_html: str = "",
    report_end_html: str = "",
) -> str:
    """
    Assemble full `#print-root > .packet-print-inner` HTML by stamping each
    roster entry onto its matching unique version template.
    """
    if not isinstance(templates, Mapping) or not templates:
        raise ValueError("قوالب النماذج الفريدة مفقودة.")
    if not isinstance(roster, Sequence) or isinstance(roster, (str, bytes)) or not roster:
        raise ValueError("قائمة طلاب المظروف فارغة.")

    parts: list[str] = ['<div id="print-root"><div class="packet-print-inner">']
    if report_start_html:
        parts.append(str(report_start_html))

    for student in roster:
        vid = str(student.get("version_id") or "")
        tpl = templates.get(vid)
        if tpl is None:
            raise ValueError(f"قالب النموذج ({vid}) غير موجود ضمن القوالب المرسلة.")
        parts.append(stamp_student_into_template(str(tpl), student))

    if report_end_html:
        parts.append(str(report_end_html))
    parts.append("</div></div>")
    return "".join(parts)
