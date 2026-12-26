"""
Subject-mismatch guard for imported ready-made exam models.

Prevents uploading a model belonging to one subject (e.g. الاجتماعيات / social)
into an exam belonging to a different subject (e.g. الأحياء / biology), even if
the user renames/renumbers the model code (e.g. PAT07 -> M07 or sequence #31).

Designed to avoid false positives:
- Generic filenames/sheets like `model1.xlsx`, `PT1.xlsx`, `Sheet1` emit NO error.
- Only flags an error when BOTH target subject AND uploaded model metadata
  unambiguously resolve to different, incompatible canonical subjects.
"""

import re

_ARABIC_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")
_SPLIT_TOKENS_RE = re.compile(r"[\s_\-./\\()\[\]{},;:+|0-9]+")

# Canonical subject registry: key -> (display_ar, token aliases, compatible keys)
_SUBJECT_REGISTRY = {
    "biology": (
        "الأحياء",
        ("احياء", "biology", "bio"),
        {"biology"},
    ),
    "chemistry": (
        "الكيمياء",
        ("كيمياء", "كيميائي", "chemistry", "chem"),
        {"chemistry"},
    ),
    "physics": (
        "الفيزياء",
        ("فيزياء", "فيزيائي", "physics", "phys"),
        {"physics"},
    ),
    "mathematics": (
        "الرياضيات",
        ("رياضيات", "رياضي", "math", "mathematics", "algebra", "calculus", "geometry"),
        {"mathematics"},
    ),
    "quran": (
        "القرآن الكريم",
        ("قران", "قراني", "تلاوه", "تجويد", "quran", "quraan"),
        {"quran", "islamic"},
    ),
    "islamic": (
        "التربية الإسلامية",
        ("اسلاميه", "اسلامي", "اسلا", "ايمان", "فقه", "توحيد", "سيره", "حديث", "عقيده", "islamic", "islam"),
        {"islamic", "quran"},
    ),
    "arabic": (
        "اللغة العربية",
        ("عربيه", "عربي", "نحو", "صرف", "بلاغه", "ادب", "arabic"),
        {"arabic"},
    ),
    "english": (
        "اللغة الإنجليزية",
        ("انجليزيه", "انجليزي", "انكليزيه", "انكليزي", "english", "eng"),
        {"english"},
    ),
    "social": (
        "الاجتماعيات",
        ("اجتماعيات", "اجتماعي", "social", "socialstudies"),
        {"social", "history", "geography", "civic"},
    ),
    "history": (
        "التاريخ",
        ("تاريخ", "تاريخي", "history", "hist"),
        {"history", "social"},
    ),
    "geography": (
        "الجغرافيا",
        ("جغرافيا", "جغرافي", "geography", "geo"),
        {"geography", "social"},
    ),
    "civic": (
        "التربية الوطنية",
        ("وطنيه", "وطني", "civic", "civics"),
        {"civic", "social"},
    ),
    "computer": (
        "الحاسوب",
        ("حاسوب", "كمبيوتر", "برمجه", "computer", "cs"),
        {"computer"},
    ),
}

_ALIAS_TO_KEY = {}
for _key, (_label, _aliases, _compat) in _SUBJECT_REGISTRY.items():
    for _alias in _aliases:
        _ALIAS_TO_KEY[_alias] = _key


def normalize_subject_text(text: str) -> str:
    """Normalizes Arabic/English text for token comparison."""
    if not text:
        return ""
    out = _ARABIC_DIACRITICS_RE.sub("", str(text).strip().lower())
    out = (
        out.replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ة", "ه")
        .replace("ى", "ي")
        .replace("ؤ", "و")
        .replace("ئ", "ي")
    )
    return out


def _extract_subject_keys(text: str) -> set:
    norm = normalize_subject_text(text)
    if not norm:
        return set()
    found = set()
    for raw_tok in _SPLIT_TOKENS_RE.split(norm):
        tok = raw_tok.strip()
        if not tok:
            continue
        candidates = [tok]
        if tok.startswith("ال") and len(tok) > 3:
            candidates.append(tok[2:])
        if tok.startswith("و") and len(tok) > 3:
            rest = tok[1:]
            candidates.append(rest)
            if rest.startswith("ال") and len(rest) > 3:
                candidates.append(rest[2:])
        for cand in candidates:
            key = _ALIAS_TO_KEY.get(cand)
            if key:
                found.add(key)
    return found


def get_exam_subject_name(exam) -> str:
    """Returns the best human-readable subject name for an Exam instance."""
    if not exam:
        return ""
    if getattr(exam, "school_subject", None) and exam.school_subject.name_ar:
        return exam.school_subject.name_ar.strip()
    if getattr(exam, "subject", None) and exam.subject.name_ar:
        return exam.subject.name_ar.strip()
    return ""


def check_model_subject_mismatch(model: dict, target_subject_name: str):
    """
    Returns an error dict (`ERR_SUBJECT_MISMATCH`) if the model unambiguously
    belongs to a different subject than `target_subject_name`, else `None`.
    """
    target_keys = _extract_subject_keys(target_subject_name)
    if not target_keys:
        return None

    # Allow any subject compatible with any target key (e.g. social <-> history/geography)
    allowed_keys = set()
    for tk in target_keys:
        allowed_keys.update(_SUBJECT_REGISTRY[tk][2])

    probe_text = " ".join(
        part for part in (
            str(model.get("source_file_name") or ""),
            str(model.get("source_sheet_name") or ""),
        )
        if part
    )
    detected_keys = _extract_subject_keys(probe_text)
    if not detected_keys:
        return None

    if detected_keys & allowed_keys:
        return None

    # Pick deterministic display label for the mismatched subject
    primary_detected = sorted(detected_keys)[0]
    detected_label = _SUBJECT_REGISTRY[primary_detected][0]
    expected_label = str(target_subject_name).strip() or _SUBJECT_REGISTRY[sorted(target_keys)[0]][0]
    return {
        "code": "ERR_SUBJECT_MISMATCH",
        "detected_subject": detected_label,
        "expected_subject": expected_label,
        "message": (
            f"تعذر قبول النموذج: الملف يخص مادة ({detected_label}) "
            f"بينما الاختبار المستهدف لمادة ({expected_label})."
        ),
    }


def annotate_models_subject_mismatch(models: list, validation_report: dict, target_subject_name: str) -> int:
    """
    Mutates `models` and `validation_report` in place to attach `ERR_SUBJECT_MISMATCH`
    errors whenever a model belongs to a different subject than `target_subject_name`.
    Returns the number of mismatched models found.
    """
    if not models or not target_subject_name:
        return 0
    mismatches = 0
    for m in models:
        if not isinstance(m, dict):
            continue
        existing_errs = m.setdefault("errors", [])
        if any(e.get("code") == "ERR_SUBJECT_MISMATCH" for e in existing_errs):
            continue
        err = check_model_subject_mismatch(m, target_subject_name)
        if err:
            existing_errs.append(err)
            m["status"] = "error"
            mismatches += 1
    if mismatches and isinstance(validation_report, dict):
        validation_report["total_errors"] = int(validation_report.get("total_errors") or 0) + mismatches
        validation_report["can_commit"] = False
    return mismatches
