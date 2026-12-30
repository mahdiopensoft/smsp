"""Official manual administrative sheet status mapping (no migration needed).

Maps reviewer-selected statuses to `StudentSubjectStatusChoice` ministerial codes,
stores the decision in `Submission.layout_result["admin_status"]`, and syncs
`StudentExamRegistration.isPresent`.
"""

from __future__ import annotations

from typing import Any

from exams.models.StudentExamRegistration import StudentExamRegistration
from submissions.models.Submission import Submission

ADMIN_STATUS_REGULAR = "regular"
ADMIN_STATUS_ABSENT = "absent"
ADMIN_STATUS_CHEATING = "cheating"
ADMIN_STATUS_DISRUPTION = "disruption"
ADMIN_STATUS_PHONE = "phone"
ADMIN_STATUS_OTHER = "other"

ADMIN_STATUS_META: dict[str, dict[str, Any]] = {
    ADMIN_STATUS_REGULAR: {"label": "منتظم (حاضر)", "code": "0.0", "is_present": True, "color": "success", "requires_note": False},
    ADMIN_STATUS_ABSENT: {"label": "غائب", "code": "0.1", "is_present": False, "color": "error", "requires_note": False},
    ADMIN_STATUS_CHEATING: {"label": "غش", "code": "0.3", "is_present": True, "color": "error", "requires_note": True},
    ADMIN_STATUS_DISRUPTION: {"label": "شغب / حرمان", "code": "0.4", "is_present": True, "color": "warning", "requires_note": True},
    ADMIN_STATUS_PHONE: {"label": "تلفون / محجوب", "code": "0.8", "is_present": True, "color": "warning", "requires_note": True},
    ADMIN_STATUS_OTHER: {"label": "أخرى", "code": "0.8", "is_present": True, "color": "secondary", "requires_note": True},
}

ADMIN_STATUS_CHOICES: list[dict[str, Any]] = [
    {"value": k, "title": v["label"], "label": v["label"], "code": v["code"], "color": v["color"], "requires_note": v["requires_note"]}
    for k, v in ADMIN_STATUS_META.items()
]


def normalize_admin_status(raw: Any) -> str:
    val = str(raw or "").strip().lower()
    return val if val in ADMIN_STATUS_META else ADMIN_STATUS_REGULAR


def get_submission_admin_status(sub: Submission) -> str:
    lr = sub.layout_result or {}
    raw = str(lr.get("admin_status") or "").strip().lower()
    return raw if raw in ADMIN_STATUS_META else ADMIN_STATUS_REGULAR


def get_admin_status_label(code: str) -> str:
    return str(ADMIN_STATUS_META.get(normalize_admin_status(code), ADMIN_STATUS_META[ADMIN_STATUS_REGULAR])["label"])


def apply_admin_status_dict(sub: Submission, status_code: str, *, note: str = "", reviewer_label: str = "") -> dict[str, Any]:
    """Update `sub.layout_result` dict with official admin status metadata (caller saves)."""
    norm = normalize_admin_status(status_code)
    meta = ADMIN_STATUS_META[norm]
    lr = dict(sub.layout_result or {})
    lr["admin_status"] = norm
    lr["admin_status_label"] = meta["label"]
    lr["admin_status_code"] = meta["code"]
    if note:
        lr["admin_status_note"] = note[:255]
    if reviewer_label:
        lr["admin_status_by"] = reviewer_label
    sub.layout_result = lr
    return lr


def sync_registration_presence(registration_ids: list[int], status_code: str) -> None:
    """Persist `isPresent` on `StudentExamRegistration` matching the official admin status."""
    clean_ids = [int(i) for i in registration_ids if i]
    if not clean_ids:
        return
    is_present = bool(ADMIN_STATUS_META[normalize_admin_status(status_code)]["is_present"])
    StudentExamRegistration.objects.filter(id__in=clean_ids).update(isPresent=is_present)
