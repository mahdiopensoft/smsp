"""
Excel Ready-Made Exam Models Parser, Image Extractor & Pre-Commit Validator.

Supports:
1. Separate Excel files (e.g. 30 files -> 30 ExamVersions, sorted with Natural Sort)
2. Multi-sheet Excel workbook (1 file with N sheets -> N ExamVersions)
3. Single-sheet Excel with a `model_code` column grouping rows per model

Guarantees:
- Zero shuffling: questions and options keep 100% verbatim Excel order.
- Verbatim Arabic/Uthmani Quranic diacritics preservation (UTF-8 NFC, never stripped).
- Embedded image extraction from `.xlsx` (standard openpyxl anchors + Excel 365 Place-in-Cell).
- Strict per-question, per-model (including numbering sequence/duplicate checks), and cross-model auditing.
"""

import base64
import io
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from typing import Optional

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side


def _convert_xls_to_xlsx_bytes(fname: str, raw_bytes: bytes) -> bytes:
    """
    تحويل ذكي وسريع لملفات Excel القديمة (.xls) إلى (.xlsx) في الذاكرة:
      1. إذا لم يحتوي ملف .xls على صور مضمّنة داخل BIFF/OLE (وهو حال 100% من ملفات الوزارة):
         يُقرأ مباشرة عبر `xlrd` في ~5ms لكل ملف (أسرع بـ 300x من تشغيل LibreOffice).
      2. إذا اكتُشفت صور مضمّنة داخل ملف .xls نفسه (PNG/JPEG signatures):
         يُحوَّل عبر LibreOffice headless للحفاظ على الصور المضمّنة 100%.
    """
    if raw_bytes[:4] == b"PK\x03\x04":
        return raw_bytes

    has_embedded_img = (b"\x89PNG" in raw_bytes) or (b"\xff\xd8\xff" in raw_bytes)
    if has_embedded_img:
        soffice_bin = shutil.which("soffice") or shutil.which("libreoffice")
        if soffice_bin:
            with tempfile.TemporaryDirectory(prefix="qb_xls_conv_") as tmpdir:
                in_path = os.path.join(tmpdir, "input.xls")
                out_path = os.path.join(tmpdir, "input.xlsx")
                profile_dir = os.path.join(tmpdir, "lo_profile")
                with open(in_path, "wb") as fh:
                    fh.write(raw_bytes)
                try:
                    proc = subprocess.run(
                        [
                            soffice_bin,
                            "--headless",
                            "--nologo",
                            "--nodefault",
                            "--nofirststartwizard",
                            f"-env:UserInstallation=file://{profile_dir}",
                            "--convert-to",
                            "xlsx",
                            "--outdir",
                            tmpdir,
                            in_path,
                        ],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        timeout=45,
                        check=False,
                    )
                    if proc.returncode == 0 and os.path.exists(out_path):
                        with open(out_path, "rb") as fh:
                            converted = fh.read()
                        if converted[:4] == b"PK\x03\x04":
                            return converted
                except Exception:
                    pass

    # Fast native path via xlrd (~5ms per file, full Arabic UTF-8 fidelity)
    try:
        import xlrd

        book = xlrd.open_workbook(file_contents=raw_bytes)
        wb = openpyxl.Workbook()
        default_ws = wb.active
        for s_idx in range(book.nsheets):
            sh = book.sheet_by_index(s_idx)
            ws = default_ws if s_idx == 0 else wb.create_sheet()
            ws.title = (sh.name or f"Sheet{s_idx + 1}")[:31]
            for r in range(sh.nrows):
                for c in range(sh.ncols):
                    cell = sh.cell(r, c)
                    val = cell.value
                    if cell.ctype == xlrd.XL_CELL_NUMBER and isinstance(val, float) and val.is_integer():
                        val = int(val)
                    ws.cell(row=r + 1, column=c + 1, value=val)
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()
    except Exception as exc:
        raise ValueError(f"تعذر قراءة ملف Excel القديم '{fname}' (.xls): {exc}") from exc


def _ensure_xlsx_bytes(fname: str, raw_bytes: bytes) -> bytes:
    """يضمن دائماً إرجاع بايتات صالحة بصيغة .xlsx سواء كان الإدخال .xlsx أو .xlsm أو .xls."""
    if raw_bytes[:4] == b"PK\x03\x04":
        return raw_bytes
    if fname.lower().endswith(".xls") or raw_bytes[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        return _convert_xls_to_xlsx_bytes(fname, raw_bytes)
    return raw_bytes


# ──────────────────────────────────────────────────────────────────────────────
# Header Synonyms for Flexible Column Auto-Mapping
# ──────────────────────────────────────────────────────────────────────────────
COLUMN_SYNONYMS = {
    "subject_name": [
        "المادة", "اسم المادة", "المادة الدراسية", "subject", "subject_name",
    ],
    "model_code": [
        "رقم النموذج", "النموذج", "رمز النموذج", "اسم النموذج", "نموذج",
        "model", "model_code", "version", "version_code", "form",
    ],
    "question_number": [
        "رقم السؤال", "رقم", "م", "#", "الرقم", "الترقيم", "ترقيم", "ت", "س",
        "question_number", "question_no", "q_no", "no", "num", "number", "order",
    ],
    "section_header": [
        "رأس السؤال", "راس السؤال", "اسم فقرة السؤال", "فقرة السؤال", "نص الفقرة",
        "المقطع", "المقطع القرآني", "الآيات", "القسم",
        "الفقرة", "عنوان القسم", "ترويسة", "section", "section_header", "header", "passage",
    ],
    "question_type": [
        "نوع السؤال", "النوع", "نوع", "type", "question_type", "qtype",
    ],
    "content": [
        "نص السؤال", "السؤال", "المسألة", "سؤال", "متن السؤال", "المنطوق",
        "question", "content", "question_text", "text", "stem",
    ],
    "question_image": [
        "صورة السؤال", "الصورة", "صورة", "مرفق السؤال", "image", "question_image",
    ],
    "opt_1": [
        "الخيار أ", "خيار أ", "أ", "ا", "الخيار 1", "خيار 1", "الخيار الأول", "الخيار الاول",
        "الإجابة أ", "الاجابة أ", "أ)", "1", "option 1", "option1", "opt1", "option a", "a",
    ],
    "opt_2": [
        "الخيار ب", "خيار ب", "ب", "الخيار 2", "خيار 2", "الخيار الثاني",
        "الإجابة ب", "الاجابة ب", "ب)", "2", "option 2", "option2", "opt2", "option b", "b",
    ],
    "opt_3": [
        "الخيار ج", "خيار ج", "ج", "الخيار 3", "خيار 3", "الخيار الثالث",
        "الإجابة ج", "الاجابة ج", "ج)", "3", "option 3", "option3", "opt3", "option c", "c",
    ],
    "opt_4": [
        "الخيار د", "خيار د", "د", "الخيار 4", "خيار 4", "الخيار الرابع",
        "الإجابة د", "الاجابة د", "د)", "4", "option 4", "option4", "opt4", "option d", "d",
    ],
    "opt_5": [
        "الخيار هـ", "الخيار ه", "خيار 5", "الخيار 5", "الخيار الخامس",
        "هـ", "ه", "5", "option 5", "option5", "opt5", "option e", "e",
    ],
    "correct_answer": [
        "الإجابة الصحيحة", "الاجابة الصحيحة", "الإجابة النموذجية", "الاجابة النموذجية",
        "الإجابة", "الاجابة", "الحل الصحيح", "الحل", "المفتاح", "مفتاح الإجابة",
        "correct_answer", "correct", "answer", "answer_key", "key",
    ],
    "mark": [
        "الدرجة", "الدرجه", "درجة السؤال", "درجة", "الوزن", "النقاط",
        "mark", "marks", "score", "weight", "points", "grade",
    ],
}

ARABIC_DIGITS_TRANS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def natural_sort_key(text: str):
    """Natural sort key so 'نموذج 2' always sorts before 'نموذج 10'."""
    s = (text or "").translate(ARABIC_DIGITS_TRANS)
    parts = re.split(r"(\d+)", s)
    return [int(p) if p.isdigit() else p.lower().strip() for p in parts]


def _normalize_header(val) -> str:
    if val is None:
        return ""
    s = str(val).strip().translate(ARABIC_DIGITS_TRANS)
    # Remove extra whitespace and common punctuation around headers ONLY (never applied to question content!)
    s = re.sub(r"[\s_\-:：\*]+", " ", s).strip().lower()
    return s


def _preserve_text(val) -> str:
    """Preserves full Arabic & Uthmani Quranic diacritics strictly in UTF-8 NFC."""
    if val is None:
        return ""
    s = str(val)
    # Preserve line breaks inside multi-line Quranic questions, trim outer whitespace only
    s = unicodedata.normalize("NFC", s).strip()
    return s


def _detect_columns(header_row: list, custom_map: dict = None) -> dict:
    """
    Maps canonical field names -> 0-based column indices.
    Respects custom_map overrides when provided.
    """
    detected = {}
    norm_headers = [_normalize_header(c) for c in header_row]

    # Build lookup from normalized synonym -> canonical field
    syn_lookup = {}
    for field, syns in COLUMN_SYNONYMS.items():
        for syn in syns:
            syn_lookup[_normalize_header(syn)] = field

    for col_idx, nh in enumerate(norm_headers):
        if not nh:
            continue
        if nh in syn_lookup:
            field = syn_lookup[nh]
            if field not in detected:
                detected[field] = col_idx

    # Secondary substring match for unmatched fields (e.g. "نص السؤال (عربي)")
    for col_idx, nh in enumerate(norm_headers):
        if not nh or col_idx in detected.values():
            continue
        for field, syns in COLUMN_SYNONYMS.items():
            if field in detected:
                continue
            for syn in syns:
                ns = _normalize_header(syn)
                if len(ns) >= 3 and ns in nh:
                    detected[field] = col_idx
                    break

    # Apply explicit custom overrides (field -> 0-based col index or header text)
    if custom_map and isinstance(custom_map, dict):
        for field, target in custom_map.items():
            if target is None or target == "":
                continue
            if isinstance(target, int) or (isinstance(target, str) and target.isdigit()):
                idx = int(target)
                if 0 <= idx < len(header_row):
                    detected[field] = idx
            else:
                nt = _normalize_header(target)
                for col_idx, nh in enumerate(norm_headers):
                    if nh == nt:
                        detected[field] = col_idx
                        break

    return detected


def _guess_mime(img_bytes: bytes, ext_hint: str = "png") -> tuple:
    """Returns (mime_type, ext) from raw image magic bytes."""
    if img_bytes.startswith(b"\x89PNG"):
        return "image/png", "png"
    if img_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", "jpg"
    if img_bytes.startswith(b"GIF8"):
        return "image/gif", "gif"
    if img_bytes.startswith(b"RIFF") and img_bytes[8:12] == b"WEBP":
        return "image/webp", "webp"
    ext = (ext_hint or "png").lower().lstrip(".")
    if ext == "jpeg":
        ext = "jpg"
    mime = f"image/{'jpeg' if ext == 'jpg' else ext}"
    return mime, ext


def _save_staged_image(raw_bytes: bytes, fallback_ext: str = "png") -> str:
    """
    Persists an extracted Excel image into MEDIA_ROOT/staged_ready_models/<uuid32>.<ext>
    and returns its clean `/media/staged_ready_models/<uuid32>.<ext>` URL.
    """
    import time
    import uuid
    from django.conf import settings as django_settings

    _, ext = _guess_mime(raw_bytes, fallback_ext)
    safe_ext = ext if ext in ("png", "jpg", "jpeg", "gif", "webp") else "png"
    staged_dir = os.path.join(django_settings.MEDIA_ROOT, "staged_ready_models")
    os.makedirs(staged_dir, exist_ok=True)

    # Opportunistic cleanup of stale staged files (>24 hours old)
    try:
        cutoff = time.time() - 86400
        for fname in os.listdir(staged_dir):
            fpath = os.path.join(staged_dir, fname)
            if os.path.isfile(fpath) and os.path.getmtime(fpath) < cutoff:
                os.remove(fpath)
    except Exception:
        pass

    filename = f"{uuid.uuid4().hex}.{safe_ext}"
    full_path = os.path.join(staged_dir, filename)
    with open(full_path, "wb") as fp:
        fp.write(raw_bytes)
    return f"/media/staged_ready_models/{filename}"


def _extract_embedded_images(ws, raw_xlsx_bytes: bytes = None, sheet_index_1based: int = 1) -> dict:
    """
    Extracts ALL embedded images in an openpyxl worksheet and maps them to
    (row_1based, col_1based) -> `/media/staged_ready_models/<uuid32>.<ext>`.

    Supports:
    1. Standard floating/anchored openpyxl images (`ws._images`)
    2. Excel 365+ "Place in Cell" images (`xl/richData/` + `vm` attributes)
    """
    images_by_cell = {}

    # 1. Standard openpyxl anchored images
    for img in getattr(ws, "_images", []):
        try:
            anchor = getattr(img, "anchor", None)
            from_marker = getattr(anchor, "_from", None)
            if from_marker is None:
                continue
            # openpyxl anchors are 0-based; convert to 1-based row/col
            r = int(from_marker.row) + 1
            c = int(from_marker.col) + 1
            raw_bytes = img._data() if callable(getattr(img, "_data", None)) else getattr(img, "_data", None)
            if not raw_bytes:
                continue
            fmt = getattr(img, "format", "png") or "png"
            images_by_cell[(r, c)] = _save_staged_image(raw_bytes, fmt)
        except Exception:
            continue

    # 2. Excel 365+ "Place in Cell" images via zip inspection (if present)
    if raw_xlsx_bytes:
        try:
            with zipfile.ZipFile(io.BytesIO(raw_xlsx_bytes)) as zf:
                names = set(zf.namelist())
                if "xl/metadata.xml" in names and "xl/richData/rdrichvaluestructure.xml" in names:
                    # Map rId -> media path in richData rels
                    rels_path = "xl/richData/_rels/richValueRel.xml.rels"
                    rel_xml_path = "xl/richData/richValueRel.xml"
                    rv_path = "xl/richData/rdrichvalue.xml"
                    if rels_path in names and rel_xml_path in names and rv_path in names:
                        rels_root = ET.fromstring(zf.read(rels_path))
                        rid_to_target = {}
                        for rel in rels_root:
                            rid = rel.attrib.get("Id")
                            tgt = rel.attrib.get("Target", "")
                            if rid and tgt:
                                norm_tgt = os.path.normpath(os.path.join("xl/richData", tgt)).replace("\\", "/")
                                rid_to_target[rid] = norm_tgt

                        rel_list_root = ET.fromstring(zf.read(rel_xml_path))
                        idx_to_media = []
                        for rel_el in rel_list_root:
                            for k, v in rel_el.attrib.items():
                                if k.endswith("id") and v in rid_to_target:
                                    idx_to_media.append(rid_to_target[v])

                        rv_root = ET.fromstring(zf.read(rv_path))
                        rv_to_media = []
                        for rv in rv_root:
                            v_els = [child.text for child in rv if child.tag.endswith("v")]
                            media_target = None
                            if v_els and v_els[0] and v_els[0].isdigit():
                                m_idx = int(v_els[0])
                                if 0 <= m_idx < len(idx_to_media):
                                    media_target = idx_to_media[m_idx]
                            rv_to_media.append(media_target)

                        sheet_xml_path = f"xl/worksheets/sheet{sheet_index_1based}.xml"
                        if sheet_xml_path in names and rv_to_media:
                            s_root = ET.fromstring(zf.read(sheet_xml_path))
                            for c_el in s_root.iter():
                                if not c_el.tag.endswith("}c") and c_el.tag != "c":
                                    continue
                                vm = c_el.attrib.get("vm")
                                ref = c_el.attrib.get("r")
                                if vm and ref and vm.isdigit():
                                    vm_idx = int(vm) - 1
                                    if 0 <= vm_idx < len(rv_to_media) and rv_to_media[vm_idx]:
                                        m_path = rv_to_media[vm_idx]
                                        if m_path in names:
                                            m = re.match(r"^([A-Z]+)(\d+)$", ref)
                                            if m:
                                                col_letters, row_str = m.group(1), m.group(2)
                                                col_idx = openpyxl.utils.column_index_from_string(col_letters)
                                                row_idx = int(row_str)
                                                if (row_idx, col_idx) not in images_by_cell:
                                                    raw_img = zf.read(m_path)
                                                    ext = os.path.splitext(m_path)[1].lstrip(".") or "png"
                                                    images_by_cell[(row_idx, col_idx)] = _save_staged_image(raw_img, ext)
        except Exception:
            pass

    return images_by_cell


def _infer_question_type(
    raw_type: str,
    options: list,
    raw_answer: str,
    content: str = "",
    section_header: str = "",
) -> str:
    """Maps Arabic/English question type strings to canonical Question.TypeChoices."""
    t = _normalize_header(raw_type)
    if any(k in t for k in ["صح", "خطأ", "خطا", "صواب", "true", "false", "tf"]):
        return "True/False"
    if any(k in t for k in ["مقال", "انشائ", "إنشائ", "essay", "open"]):
        return "Essay"
    if any(k in t for k in ["متعددة", "multiple"]):
        return "Multiple Choice"
    if any(k in t for k in ["اختيار", "خيارات", "single", "mcq"]):
        return "Single Choice"

    # Auto-infer from answer, section instruction, or stem pattern when type column is omitted
    ans_str = str(raw_answer or "").strip().translate(ARABIC_DIGITS_TRANS)
    if re.match(r"^[12]\.0+$", ans_str):
        ans_str = ans_str.split(".")[0]
    ans_norm = _normalize_header(ans_str)

    if ans_norm in ("صح", "ص", "صواب", "خطأ", "خطا", "خ", "true", "false", "t", "f"):
        if len(options) <= 2:
            return "True/False"

    if len(options) == 0:
        # 1. نمط اختبارات الوزارة اليمنية: رأس الفقرة يذكر (ص)/(خ) أو صح/خطأ
        sec_norm = _normalize_header(section_header)
        sec_indicates_tf = (
            ("ص" in sec_norm and "خ" in sec_norm and ("الصحيح" in sec_norm or "الخطا" in sec_norm or "خطا" in sec_norm))
            or ("صح" in sec_norm and ("خطا" in sec_norm or "الخطا" in sec_norm))
            or ("صواب" in sec_norm and ("خطا" in sec_norm or "الخطا" in sec_norm))
            or ("العباره الصحيحه" in sec_norm or "العبارة الصحيحة" in sec_norm)
        )
        # 2. نمط نص السؤال المسبوق بقوسين فارغين "(     ) ..." لفقرات صح وخطأ
        stem_has_tf_parens = bool(re.match(r"^\s*[\(\[]\s*[\)\]]", str(content or "")))
        # 3. الإجابة 1 (صح) أو 2 (خطأ) بدون خيارات
        ans_is_binary_code = ans_norm in ("1", "2", "ا", "أ", "ب", "a", "b")

        if sec_indicates_tf or (stem_has_tf_parens and ans_is_binary_code):
            return "True/False"
        return "Essay"

    if len(options) == 2:
        opt_texts = [_normalize_header(o.get("text")) for o in options]
        if any(x in ("صح", "صواب", "true") for x in opt_texts) and any(x in ("خطأ", "خطا", "false") for x in opt_texts):
            return "True/False"
    return "Single Choice"


def _resolve_correct_option_index(raw_answer: str, q_type: str, options: list):
    """
    Resolves the 0-based index of the correct option across all common supervisor formats:
    - Arabic letters: أ/ا/إ/آ (0), ب (1), ج (2), د (3), هـ/ه (4)
    - English letters: A/B/C/D/E (0..4)
    - Numbers: 1..5 (Western or Arabic-Indic)
    - True/False: صح/ص/صواب/true -> 0, خطأ/خطا/خ/false -> 1
    - Exact option text match
    Returns int index or None if invalid.
    """
    if raw_answer is None:
        return None
    s = str(raw_answer).strip().translate(ARABIC_DIGITS_TRANS)
    if not s:
        return None
    if re.match(r"^\d+\.0+$", s):
        s = s.split(".")[0]
    s_clean = re.sub(r"[\(\)\[\]\.\-،,]+", "", s).strip()
    s_lower = s_clean.lower()

    if q_type == "True/False":
        if s_lower in ("صح", "ص", "صواب", "true", "t", "yes", "نعم", "1", "a", "أ", "ا"):
            return 0
        if s_lower in ("خطأ", "خطا", "خ", "false", "f", "no", "لا", "2", "b", "ب"):
            return 1
        return None

    letter_map = {
        "أ": 0, "ا": 0, "إ": 0, "آ": 0, "a": 0, "1": 0, "الأول": 0, "الاول": 0,
        "ب": 1, "b": 1, "2": 1, "الثاني": 1,
        "ج": 2, "c": 2, "3": 2, "الثالث": 2,
        "د": 3, "d": 3, "4": 3, "الرابع": 3,
        "هـ": 4, "ه": 4, "e": 4, "5": 4, "الخامس": 4,
    }
    if s_lower in letter_map:
        idx = letter_map[s_lower]
        if 0 <= idx < len(options):
            return idx

    # Match prefixes like "خيار 1" or "الخيار ب"
    for prefix in ("الخيار ", "خيار ", "الإجابة ", "الاجابة ", "option "):
        if s_lower.startswith(prefix):
            rem = s_lower[len(prefix):].strip()
            if rem in letter_map and 0 <= letter_map[rem] < len(options):
                return letter_map[rem]

    # Exact text match against options
    s_nfc = unicodedata.normalize("NFC", s).strip()
    for idx, opt in enumerate(options):
        if opt.get("text") and unicodedata.normalize("NFC", opt["text"]).strip() == s_nfc:
            return idx

    return None


def _extract_model_number_hint(label: str, fallback_seq: int) -> int:
    """Extracts trailing/embedded integer from a filename or sheet name (e.g. 'نموذج 14' -> 14)."""
    s = (label or "").translate(ARABIC_DIGITS_TRANS)
    nums = re.findall(r"\d+", s)
    if nums:
        val = int(nums[-1])
        if 1 <= val <= 999:
            return val
    return fallback_seq


def _is_valid_exam_schema(col_map: dict) -> bool:
    """
    Strict Schema Gate: rejects foreign/unrelated Excel files (e.g. payroll, student rosters, invoices).
    A valid exam model sheet MUST recognize the `content` (question text) column AND at least one
    exam-related column (correct_answer, options, question_type, mark, or question_number).
    """
    if not col_map or "content" not in col_map:
        return False
    supporting_fields = {"correct_answer", "opt_1", "opt_2", "question_type", "mark", "question_number"}
    return any(f in col_map for f in supporting_fields)


def _find_header_row(ws) -> int:
    """
    Scans the first 10 rows to locate the header row (handles optional title banner rows above headers).
    Returns 1-based row index of the header row (defaults to 1).
    """
    best_row = 1
    best_score = -1
    max_scan = min(10, ws.max_row or 1)
    for r in range(1, max_scan + 1):
        vals = [ws.cell(row=r, column=c).value for c in range(1, (ws.max_column or 1) + 1)]
        detected = _detect_columns(vals)
        # Prefer rows that recognize `content` + at least one other key column
        score = len(detected) + (3 if "content" in detected else 0) + (2 if "correct_answer" in detected else 0)
        if score > best_score:
            best_score = score
            best_row = r
    return best_row


def _parse_single_table(
    ws,
    source_file_name: str,
    source_sheet_name: str,
    images_by_cell: dict,
    custom_column_map: dict = None,
    group_by_model_col: bool = False,
):
    """
    Parses a single worksheet into 1 model (or N models if `group_by_model_col=True`).
    Returns (list_of_raw_model_dicts, detected_headers, detected_column_map).
    """
    if not ws.max_row or ws.max_row < 2:
        return [], [], {}

    header_row_idx = _find_header_row(ws)
    max_col = ws.max_column or 1
    headers = [ws.cell(row=header_row_idx, column=c).value for c in range(1, max_col + 1)]
    headers_str = [_preserve_text(h) for h in headers]
    col_map = _detect_columns(headers, custom_column_map)

    # Strict Schema Gate: reject sheets that do not match exam model columns
    if not _is_valid_exam_schema(col_map):
        return [], headers_str, col_map

    # Smart Ministry Science Fix:
    # In some Ministry Science .xls sheets, the 3rd column is titled "نوع  السؤال"
    # while its cell values are purely numeric marks (1.0 / 2.0) and no "درجة السؤال" column exists.
    if "mark" not in col_map and "question_type" in col_map:
        qt_col_idx = col_map["question_type"] + 1
        sample_vals = []
        for sr in range(header_row_idx + 1, min(ws.max_row + 1, header_row_idx + 15)):
            sv = ws.cell(row=sr, column=qt_col_idx).value
            if sv is not None and str(sv).strip() != "":
                sample_vals.append(str(sv).strip().translate(ARABIC_DIGITS_TRANS))
        if sample_vals:
            all_positive_nums = True
            for sv in sample_vals:
                try:
                    if float(sv.replace(",", ".")) <= 0:
                        all_positive_nums = False
                        break
                except ValueError:
                    all_positive_nums = False
                    break
            if all_positive_nums:
                col_map["mark"] = col_map.pop("question_type")

    # Check if optional exam title banner exists in row 1 above header row
    detected_banner_title = ""
    detected_subject_name = ""
    if header_row_idx > 1:
        for r in range(1, header_row_idx):
            for c in range(1, max_col + 1):
                v = _preserve_text(ws.cell(row=r, column=c).value)
                if v and len(v) >= 6:
                    detected_banner_title = v
                    break
            if detected_banner_title:
                break

    grouped_rows = {}  # key -> list of parsed question dicts
    model_order_keys = []

    current_section_header = ""
    last_emitted_section_header = ""
    opt_keys = ["opt_1", "opt_2", "opt_3", "opt_4", "opt_5"]

    for r in range(header_row_idx + 1, ws.max_row + 1):
        row_vals = [ws.cell(row=r, column=c).value for c in range(1, max_col + 1)]
        row_has_image = any((r, c) in images_by_cell for c in range(1, max_col + 1))
        row_has_text = any(v is not None and str(v).strip() != "" for v in row_vals)
        if not row_has_text and not row_has_image:
            continue

        def get_cell(field_name):
            idx = col_map.get(field_name)
            if idx is None or idx >= len(row_vals):
                return ""
            return _preserve_text(row_vals[idx])

        def get_cell_img(field_name):
            idx = col_map.get(field_name)
            if idx is None:
                return None
            return images_by_cell.get((r, idx + 1))

        # Capture Ministry subject column if present
        if not detected_subject_name and "subject_name" in col_map:
            subj_cell = get_cell("subject_name")
            if subj_cell:
                detected_subject_name = subj_cell

        # Section header inheritance or standalone section divider row
        sec_val = get_cell("section_header")
        if sec_val:
            current_section_header = sec_val

        q_num_raw = get_cell("question_number")
        content = get_cell("content")
        q_img_ref_text = get_cell("question_image")
        q_img = get_cell_img("question_image") or get_cell_img("content")

        # Fallback: if row has an image anchored to an unmapped column and no q_img yet, attach it to question_image
        if not q_img and row_has_image:
            mapped_opt_cols = {col_map[k] + 1 for k in opt_keys if k in col_map}
            for c in range(1, max_col + 1):
                if (r, c) in images_by_cell and c not in mapped_opt_cols:
                    q_img = images_by_cell[(r, c)]
                    break

        q_type_raw = get_cell("question_type")
        ans_raw = get_cell("correct_answer")
        mark_raw = get_cell("mark")

        # Collect options in exact order
        raw_options = []
        for o_key in opt_keys:
            if o_key not in col_map:
                continue
            o_text = get_cell(o_key)
            o_img = get_cell_img(o_key)
            if o_text or o_img:
                raw_options.append({
                    "order_index": len(raw_options),
                    "text": o_text,
                    "image": o_img,
                    "is_true": False,
                })

        # Detect standalone section header row (only 1 text cell, no options, no answer, no number)
        if content and not q_num_raw and not ans_raw and not raw_options and not q_img:
            if any(k in content for k in ["أولاً", "ثانياً", "ثالثاً", "رابعاً", "القسم", "السؤال الأول", "اقرأ", "أجب عن"]):
                current_section_header = content
                continue

        q_type = _infer_question_type(
            q_type_raw,
            raw_options,
            ans_raw,
            content=content,
            section_header=current_section_header,
        )

        # Auto-populate standard صح / خطأ options for True/False when options columns are blank
        if q_type == "True/False" and len(raw_options) == 0:
            raw_options = [
                {"order_index": 0, "text": "صح", "image": None, "is_true": False},
                {"order_index": 1, "text": "خطأ", "image": None, "is_true": False},
            ]

        # Validate per-question rules
        row_errors = []
        row_warnings = []

        if not content and not q_img:
            row_errors.append({
                "code": "ERR_EMPTY_QUESTION",
                "row": r,
                "message": f"الصف {r}: لا يوجد نص سؤال ولا صورة للسؤال.",
            })

        # Parse mark
        mark_val = 1.0
        if mark_raw != "":
            try:
                mark_val = float(mark_raw.translate(ARABIC_DIGITS_TRANS).replace(",", "."))
                if mark_val <= 0:
                    row_errors.append({
                        "code": "ERR_NON_POSITIVE_MARK",
                        "row": r,
                        "message": f"الصف {r}: درجة السؤال ({mark_raw}) يجب أن تكون أكبر من الصفر.",
                    })
            except ValueError:
                row_errors.append({
                    "code": "ERR_NON_POSITIVE_MARK",
                    "row": r,
                    "message": f"الصف {r}: قيمة الدرجة ({mark_raw}) غير رقمية.",
                })

        # Parse question number if present
        parsed_q_num = None
        if q_num_raw != "":
            num_clean = re.sub(r"[^\d]", "", q_num_raw.translate(ARABIC_DIGITS_TRANS))
            if num_clean.isdigit():
                parsed_q_num = int(num_clean)
            else:
                row_warnings.append({
                    "code": "WARN_INVALID_QNUM",
                    "row": r,
                    "message": f"الصف {r}: رقم السؤال ({q_num_raw}) غير رقمي، سيتم ترقيمه تلقائياً.",
                })

        # Validate options & correct answer for objective questions
        correct_idx = None
        if q_type != "Essay":
            if q_type != "True/False" and len(raw_options) < 2:
                row_errors.append({
                    "code": "ERR_MISSING_OPTIONS",
                    "row": r,
                    "message": f"الصف {r}: سؤال اختيار من متعدد يحتوي أقل من خيارين ({len(raw_options)}).",
                })
            correct_idx = _resolve_correct_option_index(ans_raw, q_type, raw_options)
            if correct_idx is None:
                row_errors.append({
                    "code": "ERR_INVALID_ANSWER",
                    "row": r,
                    "message": f"الصف {r}: الإجابة الصحيحة ({ans_raw or 'فارغة'}) غير صالحة أو لا تطابق أي خيار.",
                })
            else:
                raw_options[correct_idx]["is_true"] = True

        # Group key (1 model per sheet OR grouped by model_code column)
        if group_by_model_col and "model_code" in col_map:
            m_key = get_cell("model_code") or "1"
        else:
            m_key = "__SINGLE__"

        if m_key not in grouped_rows:
            grouped_rows[m_key] = []
            model_order_keys.append(m_key)

        # Emit section_header only when a new section begins (avoids repeating the same Ministry instruction 50 times)
        emitted_section = ""
        if current_section_header and current_section_header != last_emitted_section_header:
            emitted_section = current_section_header
            last_emitted_section_header = current_section_header

        grouped_rows[m_key].append({
            "excel_row": r,
            "raw_question_number": parsed_q_num,
            "order_index": len(grouped_rows[m_key]) + 1,
            "section_header": emitted_section,
            "question_type": q_type,
            "content": content,
            "image": q_img,
            "question_image_ref": q_img_ref_text,
            "options": raw_options,
            "correct_option_index": correct_idx,
            "correct_answer_raw": ans_raw,
            "answer_text": ans_raw if q_type == "Essay" else "",
            "mark": round(mark_val, 2),
            "errors": row_errors,
            "warnings": row_warnings,
        })

    models_out = []
    for key in model_order_keys:
        qs = grouped_rows[key]
        models_out.append({
            "group_key": key,
            "source_file_name": source_file_name,
            "source_sheet_name": source_sheet_name,
            "detected_banner_title": detected_banner_title or (f"اختبار {detected_subject_name}" if detected_subject_name else ""),
            "detected_subject_name": detected_subject_name,
            "questions": qs,
        })

    return models_out, headers_str, col_map


_ALLOWED_QUESTION_TYPES = {
    "Single Choice",
    "Multiple Choice",
    "True/False",
    "Essay",
    "Short Answer",
    "Fill in the Blank",
}
_OBJECTIVE_QUESTION_TYPES = {"Single Choice", "Multiple Choice", "True/False"}
_STAGED_IMG_NAME_RE = re.compile(r"^[a-f0-9]{32}\.(png|jpg|jpeg|gif|webp)$")


def _validate_image_ref_on_disk(image_ref) -> Optional[str]:
    """
    Validates an image reference string (`staged_ready_models/<uuid32>.<ext>` or `data:image/...`).
    Returns an Arabic error message if invalid/missing, or None if valid.
    """
    if not image_ref:
        return None
    if not isinstance(image_ref, str):
        return "مرجع الصورة غير صالح."
    if image_ref.startswith("data:image/"):
        return None
    if "staged_ready_models/" in image_ref:
        clean_name = os.path.basename(image_ref.split("?", 1)[0])
        if not _STAGED_IMG_NAME_RE.match(clean_name):
            return f"اسم ملف الصورة المؤقت غير صالح: {clean_name}"
        try:
            from django.conf import settings as django_settings
            staged_path = os.path.join(django_settings.MEDIA_ROOT, "staged_ready_models", clean_name)
            if not os.path.isfile(staged_path):
                return f"ملف الصورة المؤقت غير موجود أو انتهت صلاحيته؛ يرجى إعادة رفع الحزمة: {clean_name}"
        except Exception:
            pass
        return None
    return "مسار الصورة غير مسموح به أمنياً."


def _normalize_fingerprint_text(val) -> str:
    """Normalizes Arabic/Latin whitespace for deterministic SHA-256 content comparison."""
    s = str(val or "").strip()
    return " ".join(s.split())


def compute_parsed_model_fingerprint(questions: list) -> str:
    """
    Computes a deterministic SHA-256 fingerprint of a parsed model's semantic content
    (question order, type, mark, normalized text, image presence, and ordered options/answers).
    Independent of uploaded filenames or UUID image paths, so re-uploading the same model
    under a different filename or code produces the EXACT same SHA-256 hash.
    """
    import hashlib
    import json as _json

    canonical = []
    for idx, q in enumerate(questions or [], start=1):
        if not isinstance(q, dict):
            continue
        q_type = str(q.get("question_type") or "Single Choice").strip().lower()
        try:
            q_mark = round(float(q.get("mark") if q.get("mark") is not None else 1.0), 3)
        except (TypeError, ValueError):
            q_mark = 1.0
        opts = []
        for opt in (q.get("options") or []):
            if not isinstance(opt, dict):
                continue
            opts.append({
                "t": _normalize_fingerprint_text(opt.get("text")),
                "ok": bool(opt.get("is_true")),
                "img": bool(opt.get("image")),
            })
        canonical.append({
            "i": idx,
            "tp": q_type,
            "mk": q_mark,
            "c": _normalize_fingerprint_text(q.get("content")),
            "img": bool(q.get("image")),
            "o": opts,
        })
    raw = _json.dumps(canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def compute_exam_version_fingerprint(version) -> str:
    """
    Computes the EXACT same canonical SHA-256 semantic fingerprint for an already-persisted
    ExamVersion in PostgreSQL so uploaded models can be matched 1:1 against saved models.
    """
    import hashlib
    import json as _json

    question_orders = (
        version.question_orders.filter(is_deleted=False)
        .order_by("orderIndex", "id")
        .select_related("question")
        .prefetch_related("question__options")
    )
    canonical = []
    for idx, qo in enumerate(question_orders, start=1):
        q = qo.question
        q_type = str(q.questionType or "Single Choice").strip().lower()
        try:
            q_mark = round(float(qo.assigned_mark if qo.assigned_mark is not None else (q.defaultMark or 1.0)), 3)
        except (TypeError, ValueError):
            q_mark = 1.0
        sorted_opts = sorted(
            [o for o in q.options.all() if not o.is_deleted],
            key=lambda o: (o.order_index, o.id),
        )
        opts = [
            {
                "t": _normalize_fingerprint_text(o.text),
                "ok": bool(o.isTrue),
                "img": bool(o.image and o.image.name),
            }
            for o in sorted_opts
        ]
        canonical.append({
            "i": idx,
            "tp": q_type,
            "mk": q_mark,
            "c": _normalize_fingerprint_text(q.content),
            "img": bool(q.image and q.image.name),
            "o": opts,
        })
    raw = _json.dumps(canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def build_existing_exam_fingerprints(exam_id) -> dict:
    """
    Returns `{ sha256_fingerprint: versionCode }` for all active ExamVersions of an exam.
    """
    from exams.models.ExamVersion import ExamVersion

    fp_map = {}
    if not exam_id:
        return fp_map
    versions = ExamVersion.objects.filter(exam_id=exam_id, is_deleted=False).order_by("sequence_order", "id")
    for v in versions:
        fp = compute_exam_version_fingerprint(v)
        if fp and fp not in fp_map:
            fp_map[fp] = v.versionCode or f"#{v.id}"
    return fp_map


def validate_and_audit_models(
    models: list,
    expected_total_marks: float = None,
    existing_version_codes: set = None,
    existing_content_fingerprints: dict = None,
    strict_media_check: bool = False,
) -> dict:
    """
    Zero-Trust Server-Side Validator & Auditor.
    Runs strict per-model (code, numbering, code & SHA-256 content duplicates, empty model), independent
    per-question structural re-validation (content/image, mark, type, options,
    correct answer consistency, optional staged media existence), and cross-model
    consistency checks.
    Mutates each model dict with `errors`, `warnings`, `status`, `questions_count`, `total_marks`,
    `content_fingerprint`, `duplicate_content_of`.
    Returns overall `validation_report`.
    """
    import math

    existing_codes = {str(c).strip().upper() for c in (existing_version_codes or set())}
    existing_fp_map = dict(existing_content_fingerprints or {})
    seen_codes = set()
    seen_fingerprints = {}
    global_errors = []
    global_warnings = []

    if not isinstance(models, list) or len(models) == 0:
        global_errors.append({
            "code": "ERR_NO_MODELS",
            "message": "لا توجد نماذج صالحة للتحقق أو الحفظ.",
        })
        models = []

    counts = []
    marks_list = []

    for m in models:
        if not isinstance(m, dict):
            global_errors.append({
                "code": "ERR_INVALID_MODEL_PAYLOAD",
                "message": "بنية بيانات أحد النماذج غير صالحة.",
            })
            continue

        m_errors = []
        m_warnings = []
        qs = m.get("questions") if isinstance(m.get("questions"), list) else []
        v_code = str(m.get("version_code") or "").strip()
        v_code_upper = v_code.upper()

        if not v_code:
            m_errors.append({
                "code": "ERR_EMPTY_MODEL_CODE",
                "message": "رمز النموذج فارغ.",
            })
        elif len(v_code) > 50:
            m_errors.append({
                "code": "ERR_MODEL_CODE_TOO_LONG",
                "message": f"رمز النموذج ({v_code[:20]}...) يتجاوز الحد الأقصى (50 حرفاً).",
            })
        elif v_code_upper in seen_codes:
            m_errors.append({
                "code": "ERR_DUPLICATE_MODEL_CODE",
                "message": f"تكرار رمز النموذج ({v_code}) داخل نفس الدفعة.",
            })
        elif v_code_upper in existing_codes:
            m_errors.append({
                "code": "ERR_DUPLICATE_MODEL_CODE",
                "message": f"رمز النموذج ({v_code}) موجود مسبقاً في هذا الاختبار (استخدم خيار استبدال نموذج إن أردت تحديثه).",
            })
        if v_code_upper:
            seen_codes.add(v_code_upper)

        if len(qs) == 0:
            m_errors.append({
                "code": "ERR_EMPTY_MODEL",
                "message": "النموذج فارغ ولا يحتوي على أي أسئلة صالحة.",
            })

        # Numbering checks within model (duplicate question numbers / gaps / out-of-order)
        raw_nums = [
            (q.get("excel_row"), q.get("raw_question_number"))
            for q in qs
            if isinstance(q, dict) and q.get("raw_question_number") is not None
        ]
        if raw_nums:
            num_counts = Counter(n for _, n in raw_nums)
            dups = sorted([n for n, cnt in num_counts.items() if cnt > 1])
            if dups:
                m_errors.append({
                    "code": "ERR_DUPLICATE_QUESTION_NUMBER",
                    "message": f"تكرار أرقام الأسئلة داخل النموذج ({v_code}): الأرقام المكررة {dups}.",
                })
            # Check strict 1..N sequence
            expected_seq = list(range(1, len(qs) + 1))
            actual_seq = [n for _, n in raw_nums]
            if len(actual_seq) == len(qs) and actual_seq != expected_seq:
                missing = sorted(set(expected_seq) - set(actual_seq))
                extra = sorted(set(actual_seq) - set(expected_seq))
                detail = []
                if missing:
                    detail.append(f"أرقام ناقصة: {missing[:10]}")
                if extra:
                    detail.append(f"أرقام خارج التسلسل: {extra[:10]}")
                if not missing and not extra:
                    detail.append("الأرقام غير مرتبة تصاعدياً من 1 إلى " + str(len(qs)))
                m_warnings.append({
                    "code": "WARN_NUMBERING_SEQUENCE",
                    "message": f"تنبيه ترقيم في النموذج ({v_code}): " + "، ".join(detail),
                })

        total_m_marks = 0.0
        for idx, q in enumerate(qs, start=1):
            if not isinstance(q, dict):
                m_errors.append({
                    "code": "ERR_INVALID_QUESTION_PAYLOAD",
                    "row": idx,
                    "message": f"السؤال رقم {idx}: بنية البيانات غير صالحة.",
                })
                continue

            q["order_index"] = idx
            row_ref = q.get("excel_row") or idx

            # Collect existing parser-level errors/warnings while tracking codes per question to avoid duplicates
            q_err_codes = set()
            for err in (q.get("errors") or []):
                if isinstance(err, dict):
                    m_errors.append(err)
                    if err.get("code"):
                        q_err_codes.add(err["code"])
            for warn in (q.get("warnings") or []):
                if isinstance(warn, dict):
                    m_warnings.append(warn)

            def _add_q_err(code: str, message: str):
                if code not in q_err_codes:
                    q_err_codes.add(code)
                    m_errors.append({"code": code, "row": row_ref, "message": message})

            # ── Independent Zero-Trust Per-Question Re-Validation ──
            q_type = str(q.get("question_type") or "Single Choice").strip()
            if q_type not in _ALLOWED_QUESTION_TYPES:
                _add_q_err(
                    "ERR_INVALID_QUESTION_TYPE",
                    f"السؤال رقم {idx}: نوع السؤال ({q_type}) غير مدعوم.",
                )

            q_content = str(q.get("content") or "").strip()
            q_image = q.get("image")
            if not q_content and not q_image:
                _add_q_err(
                    "ERR_EMPTY_QUESTION",
                    f"السؤال رقم {idx}: يجب أن يحتوي السؤال على نص أو صورة.",
                )

            if strict_media_check and q_image:
                img_err = _validate_image_ref_on_disk(q_image)
                if img_err:
                    _add_q_err("ERR_INVALID_IMAGE_REF", f"السؤال رقم {idx}: {img_err}")

            # Mark validation (finite positive number)
            raw_mark = q.get("mark")
            mark_val = None
            try:
                mark_val = float(raw_mark)
                if not math.isfinite(mark_val) or mark_val <= 0 or mark_val > 1000:
                    mark_val = None
            except (ValueError, TypeError):
                mark_val = None
            if mark_val is None:
                _add_q_err(
                    "ERR_INVALID_MARK",
                    f"السؤال رقم {idx}: درجة السؤال ({raw_mark}) غير صالحة (يجب أن تكون رقماً موجباً).",
                )
            else:
                q["mark"] = mark_val
                total_m_marks += mark_val

            # Options & correct answer consistency validation for objective questions
            options = q.get("options") if isinstance(q.get("options"), list) else []
            if q_type in _OBJECTIVE_QUESTION_TYPES:
                if len(options) < 2:
                    _add_q_err(
                        "ERR_MISSING_OPTIONS",
                        f"السؤال رقم {idx}: السؤال الموضوعي يتطلب خيارين على الأقل.",
                    )
                elif q_type == "True/False" and len(options) != 2:
                    _add_q_err(
                        "ERR_INVALID_OPTIONS_COUNT",
                        f"السؤال رقم {idx}: سؤال الصح والخطأ يجب أن يحتوي على خيارين بالضبط.",
                    )
                else:
                    # Validate option payloads & images, normalize order_index
                    true_indices = []
                    for o_idx, opt in enumerate(options):
                        if not isinstance(opt, dict):
                            _add_q_err("ERR_INVALID_OPTION", f"السؤال رقم {idx}: بنية الخيار {o_idx + 1} غير صالحة.")
                            continue
                        opt["order_index"] = o_idx
                        if strict_media_check and opt.get("image"):
                            o_img_err = _validate_image_ref_on_disk(opt.get("image"))
                            if o_img_err:
                                _add_q_err("ERR_INVALID_IMAGE_REF", f"السؤال رقم {idx} (خيار {o_idx + 1}): {o_img_err}")
                        if bool(opt.get("is_true")):
                            true_indices.append(o_idx)

                    if q_type in ("Single Choice", "True/False"):
                        raw_ci = q.get("correct_option_index")
                        resolved_ci = None
                        if raw_ci is not None and raw_ci != "":
                            try:
                                ci_int = int(raw_ci)
                                if 0 <= ci_int < len(options):
                                    resolved_ci = ci_int
                            except (ValueError, TypeError):
                                resolved_ci = None
                        if resolved_ci is None and len(true_indices) == 1:
                            resolved_ci = true_indices[0]

                        if resolved_ci is None:
                            _add_q_err(
                                "ERR_INVALID_ANSWER",
                                f"السؤال رقم {idx}: لم يتم تحديد إجابة صحيحة صالحة ضمن نطاق الخيارات (1..{len(options)}).",
                            )
                        elif true_indices and (len(true_indices) > 1 or true_indices[0] != resolved_ci):
                            _add_q_err(
                                "ERR_ANSWER_MISMATCH",
                                f"السؤال رقم {idx}: تعارض بين فهرس الإجابة الصحيحة ({resolved_ci + 1}) والخيارات المعلّمة كصحيحة.",
                            )
                        else:
                            # Guarantee 100% alignment between correct_option_index and options[*].is_true
                            q["correct_option_index"] = resolved_ci
                            for o_idx, opt in enumerate(options):
                                if isinstance(opt, dict):
                                    opt["is_true"] = (o_idx == resolved_ci)
                    elif q_type == "Multiple Choice":
                        if not true_indices:
                            _add_q_err(
                                "ERR_INVALID_ANSWER",
                                f"السؤال رقم {idx}: سؤال الاختيار المتعدد يجب أن يحتوي على إجابة صحيحة واحدة على الأقل.",
                            )

        total_m_marks = round(total_m_marks, 2)
        m["questions_count"] = len(qs)
        m["total_marks"] = total_m_marks
        m["images_count"] = sum(
            (1 if q.get("image") else 0) + sum(1 for o in q.get("options", []) if o.get("image"))
            for q in qs
            if isinstance(q, dict)
        )

        # ── Canonical SHA-256 Semantic Content Duplicate Detection (Immune to Renumbering!) ──
        m["content_fingerprint"] = None
        m["duplicate_content_of"] = None
        if len(qs) > 0:
            fp = compute_parsed_model_fingerprint(qs)
            m["content_fingerprint"] = fp
            if fp in existing_fp_map:
                matched_code = existing_fp_map[fp]
                m["duplicate_content_of"] = matched_code
                m_errors.append({
                    "code": "ERR_DUPLICATE_MODEL_CONTENT",
                    "matched_code": matched_code,
                    "message": (
                        f"محتوى هذا النموذج مكرّر ومطابق 100% للنموذج الموجود مسبقاً ({matched_code}) "
                        "— لا يمكن إعادة إدخاله حتى لو تم تغيير الرمز."
                    ),
                })
            elif fp in seen_fingerprints:
                matched_code = seen_fingerprints[fp]
                m["duplicate_content_of"] = matched_code
                m_errors.append({
                    "code": "ERR_DUPLICATE_BASKET_CONTENT",
                    "matched_code": matched_code,
                    "message": (
                        f"محتوى هذا النموذج مكرّر ومطابق 100% لنموذج آخر في نفس السلة ({matched_code})."
                    ),
                })
            else:
                seen_fingerprints[fp] = v_code or f"#{len(seen_fingerprints) + 1}"

        m["errors"] = m_errors
        m["warnings"] = m_warnings
        m["status"] = "error" if m_errors else ("warning" if m_warnings else "valid")

        if len(qs) > 0:
            counts.append((v_code, len(qs)))
            marks_list.append((v_code, total_m_marks))

    # Cross-model consistency checks
    if len(counts) > 1:
        count_freq = Counter(c for _, c in counts)
        majority_count = count_freq.most_common(1)[0][0]
        mismatched_counts = [(vc, c) for vc, c in counts if c != majority_count]
        if mismatched_counts:
            summary_str = "، ".join([f"{vc} ({c} سؤال)" for vc, c in mismatched_counts[:10]])
            msg = f"اختلاف عدد الأسئلة بين النماذج: الأغلبية ({majority_count} سؤال) بينما تختلف النماذج: {summary_str}."
            global_warnings.append({"code": "WARN_COUNT_MISMATCH", "message": msg})
            for m in models:
                if m["questions_count"] != majority_count and m["questions_count"] > 0:
                    m["warnings"].append({
                        "code": "WARN_COUNT_MISMATCH",
                        "message": f"عدد الأسئلة ({m['questions_count']}) يختلف عن بقية النماذج ({majority_count}).",
                    })
                    if m["status"] == "valid":
                        m["status"] = "warning"

    computed_total_marks = None
    if marks_list:
        marks_freq = Counter(mk for _, mk in marks_list)
        computed_total_marks = marks_freq.most_common(1)[0][0]

    target_marks = float(expected_total_marks) if expected_total_marks else computed_total_marks
    if target_marks is not None and len(marks_list) > 0:
        mismatched_marks = [(vc, mk) for vc, mk in marks_list if abs(mk - target_marks) > 0.01]
        if mismatched_marks:
            summary_str = "، ".join([f"{vc} ({mk} درجة)" for vc, mk in mismatched_marks[:10]])
            msg = f"اختلاف مجموع الدرجات عن الدرجة المعتمدة ({target_marks}): النماذج {summary_str}."
            global_warnings.append({"code": "WARN_MARKS_MISMATCH", "message": msg})
            for m in models:
                if abs(m["total_marks"] - target_marks) > 0.01 and m["questions_count"] > 0:
                    m["warnings"].append({
                        "code": "WARN_MARKS_MISMATCH",
                        "message": f"مجموع درجات النموذج ({m['total_marks']}) لا يطابق الدرجة المستهدفة ({target_marks}).",
                    })
                    if m["status"] == "valid":
                        m["status"] = "warning"

    total_errors = len(global_errors) + sum(len(m["errors"]) for m in models)
    total_warnings = len(global_warnings) + sum(len(m["warnings"]) for m in models)
    total_questions = sum(m["questions_count"] for m in models)
    total_images = sum(m["images_count"] for m in models)

    return {
        "can_commit": total_errors == 0 and len(models) > 0,
        "models_count": len(models),
        "valid_models_count": sum(1 for m in models if m["status"] == "valid"),
        "warning_models_count": sum(1 for m in models if m["status"] == "warning"),
        "error_models_count": sum(1 for m in models if m["status"] == "error"),
        "total_questions": total_questions,
        "total_images": total_images,
        "computed_total_marks": computed_total_marks,
        "total_errors": total_errors,
        "total_warnings": total_warnings,
        "global_errors": global_errors,
        "global_warnings": global_warnings,
    }


def parse_uploaded_excel_models(
    uploaded_files: list,
    import_mode: str = "separate_files",
    selected_sheets: list = None,
    custom_column_map: dict = None,
    expected_total_marks: float = None,
    existing_version_codes: set = None,
    existing_content_fingerprints: dict = None,
    start_sequence: int = 1,
) -> dict:
    """
    Main entry point for parsing uploaded Excel file(s) in any of the 3 supported modes.
    Each item in `uploaded_files` is a tuple: (filename: str, raw_bytes: bytes).
    Returns { models, available_sheets, detected_headers, detected_column_map, detected_title, validation_report }.
    """
    if import_mode == "separate_files":
        uploaded_files = sorted(uploaded_files, key=lambda pair: natural_sort_key(pair[0]))

    parsed_models = []
    available_sheets = []
    first_headers = []
    first_col_map = {}
    detected_title = ""
    auto_detected_notices = []
    rejected_files = []

    seq = start_sequence
    selected_sheets_set = set(selected_sheets) if selected_sheets else None

    def _inspect_sheet_schema(ws):
        if not ws.max_row or ws.max_row < 2:
            return False, {}, 1
        h_row = _find_header_row(ws)
        m_col = ws.max_column or 1
        hdrs = [ws.cell(row=h_row, column=c).value for c in range(1, m_col + 1)]
        cmap = _detect_columns(hdrs, custom_column_map)
        return _is_valid_exam_schema(cmap), cmap, h_row

    def _sheet_has_multiple_model_codes(ws, cmap, h_row):
        if "model_code" not in cmap:
            return False
        mc_idx = cmap["model_code"] + 1
        distinct = set()
        for r in range(h_row + 1, min(ws.max_row + 1, h_row + 500)):
            val = _preserve_text(ws.cell(row=r, column=mc_idx).value)
            if val:
                distinct.add(val)
                if len(distinct) >= 2:
                    return True
        return False

    for fname, raw_bytes in uploaded_files:
        raw_bytes = _ensure_xlsx_bytes(fname, raw_bytes)
        wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), data_only=True)
        sheet_names = list(wb.sheetnames)
        file_produced_any_model = False

        if import_mode == "multi_sheet":
            for s_idx, s_name in enumerate(sheet_names, start=1):
                ws = wb[s_name]
                is_valid_schema, _, _ = _inspect_sheet_schema(ws)
                row_cnt = max(0, (ws.max_row or 0) - 1)
                available_sheets.append({
                    "file_name": fname,
                    "sheet_name": s_name,
                    "approx_rows": row_cnt,
                    "is_valid_schema": is_valid_schema,
                    "selected": True if (is_valid_schema and (selected_sheets_set is None or s_name in selected_sheets_set)) else False,
                })
                if not is_valid_schema:
                    continue
                if selected_sheets_set is not None and s_name not in selected_sheets_set:
                    continue

                images_map = _extract_embedded_images(ws, raw_bytes, s_idx)
                raw_list, hdrs, cmap = _parse_single_table(ws, fname, s_name, images_map, custom_column_map, False)
                if hdrs and not first_headers:
                    first_headers = hdrs
                    first_col_map = cmap
                for rm in raw_list:
                    if not rm["questions"]:
                        continue
                    file_produced_any_model = True
                    if rm.get("detected_banner_title") and not detected_title:
                        detected_title = rm["detected_banner_title"]
                    num_hint = _extract_model_number_hint(s_name, seq)
                    v_code = f"M{str(num_hint).zfill(2)}"
                    parsed_models.append({
                        "sequence_order": seq,
                        "version_code": v_code,
                        "display_label": s_name or f"نموذج {str(num_hint).zfill(2)}",
                        "source_file_name": fname,
                        "source_sheet_name": s_name,
                        "questions": rm["questions"],
                    })
                    seq += 1

        elif import_mode == "single_sheet_column":
            # Pick first sheet matching exam schema
            target_pair = None
            for s_idx, s_name in enumerate(sheet_names, start=1):
                is_ok, _, _ = _inspect_sheet_schema(wb[s_name])
                if is_ok:
                    target_pair = (s_idx, s_name, wb[s_name])
                    break
            if target_pair:
                s_idx, s_name, ws = target_pair
                images_map = _extract_embedded_images(ws, raw_bytes, s_idx)
                raw_list, hdrs, cmap = _parse_single_table(ws, fname, s_name, images_map, custom_column_map, True)
                if hdrs and not first_headers:
                    first_headers = hdrs
                    first_col_map = cmap
                raw_list.sort(key=lambda rm: natural_sort_key(rm["group_key"]))
                for rm in raw_list:
                    if not rm["questions"]:
                        continue
                    file_produced_any_model = True
                    if rm.get("detected_banner_title") and not detected_title:
                        detected_title = rm["detected_banner_title"]
                    g_key = rm["group_key"]
                    num_hint = _extract_model_number_hint(g_key, seq)
                    v_code = f"M{str(num_hint).zfill(2)}" if g_key != "__SINGLE__" else f"M{str(seq).zfill(2)}"
                    label = f"نموذج {g_key}" if g_key != "__SINGLE__" and not str(g_key).startswith("نموذج") else (g_key if g_key != "__SINGLE__" else f"نموذج {str(seq).zfill(2)}")
                    parsed_models.append({
                        "sequence_order": seq,
                        "version_code": v_code,
                        "display_label": label,
                        "source_file_name": fname,
                        "source_sheet_name": s_name,
                        "questions": rm["questions"],
                    })
                    seq += 1

        else:  # separate_files WITH Smart Auto-Detection (multi-sheet & model_code column!)
            valid_sheets = []
            for s_idx, s_name in enumerate(sheet_names, start=1):
                ws = wb[s_name]
                is_ok, cmap, h_row = _inspect_sheet_schema(ws)
                if is_ok:
                    valid_sheets.append((s_idx, s_name, ws, cmap, h_row))

            if len(valid_sheets) > 1:
                # Smart Auto-Detect: User uploaded a multi-sheet workbook while in separate_files mode!
                auto_detected_notices.append(
                    f"تم اكتشاف ({len(valid_sheets)}) كشوفات (شيتات) نماذج داخل الملف «{fname}» تلقائياً وفصل كل شيت كنموذج مستقل."
                )
                for s_idx, s_name in enumerate(sheet_names, start=1):
                    ws = wb[s_name]
                    is_ok, _, _ = _inspect_sheet_schema(ws)
                    available_sheets.append({
                        "file_name": fname,
                        "sheet_name": s_name,
                        "approx_rows": max(0, (ws.max_row or 0) - 1),
                        "is_valid_schema": is_ok,
                        "selected": True if (is_ok and (selected_sheets_set is None or s_name in selected_sheets_set)) else False,
                    })

                for s_idx, s_name, ws, _, _ in valid_sheets:
                    if selected_sheets_set is not None and s_name not in selected_sheets_set:
                        continue
                    images_map = _extract_embedded_images(ws, raw_bytes, s_idx)
                    raw_list, hdrs, cmap = _parse_single_table(ws, fname, s_name, images_map, custom_column_map, False)
                    if hdrs and not first_headers:
                        first_headers = hdrs
                        first_col_map = cmap
                    for rm in raw_list:
                        if not rm["questions"]:
                            continue
                        file_produced_any_model = True
                        if rm.get("detected_banner_title") and not detected_title:
                            detected_title = rm["detected_banner_title"]
                        num_hint = _extract_model_number_hint(s_name, seq)
                        v_code = f"M{str(num_hint).zfill(2)}"
                        parsed_models.append({
                            "sequence_order": seq,
                            "version_code": v_code,
                            "display_label": s_name or f"نموذج {str(num_hint).zfill(2)}",
                            "source_file_name": fname,
                            "source_sheet_name": s_name,
                            "questions": rm["questions"],
                        })
                        seq += 1

            elif len(valid_sheets) == 1:
                s_idx, s_name, ws, cmap, h_row = valid_sheets[0]
                has_multi_col = _sheet_has_multiple_model_codes(ws, cmap, h_row)
                images_map = _extract_embedded_images(ws, raw_bytes, s_idx)
                raw_list, hdrs, cmap = _parse_single_table(ws, fname, s_name, images_map, custom_column_map, has_multi_col)
                if hdrs and not first_headers:
                    first_headers = hdrs
                    first_col_map = cmap

                if has_multi_col and len(raw_list) > 1:
                    auto_detected_notices.append(
                        f"تم اكتشاف عمود «رقم النموذج» داخل الملف «{fname}» وتقسيمه تلقائياً إلى ({len(raw_list)}) نماذج مستقلة."
                    )
                    raw_list.sort(key=lambda rm: natural_sort_key(rm["group_key"]))
                    for rm in raw_list:
                        if not rm["questions"]:
                            continue
                        file_produced_any_model = True
                        if rm.get("detected_banner_title") and not detected_title:
                            detected_title = rm["detected_banner_title"]
                        g_key = rm["group_key"]
                        num_hint = _extract_model_number_hint(g_key, seq)
                        v_code = f"M{str(num_hint).zfill(2)}"
                        label = f"نموذج {g_key}" if not str(g_key).startswith("نموذج") else g_key
                        parsed_models.append({
                            "sequence_order": seq,
                            "version_code": v_code,
                            "display_label": label,
                            "source_file_name": fname,
                            "source_sheet_name": s_name,
                            "questions": rm["questions"],
                        })
                        seq += 1
                elif raw_list and raw_list[0]["questions"]:
                    file_produced_any_model = True
                    base_stem = os.path.splitext(os.path.basename(fname))[0]
                    num_hint = _extract_model_number_hint(base_stem, seq)
                    v_code = f"M{str(num_hint).zfill(2)}"
                    if raw_list[0].get("detected_banner_title") and not detected_title:
                        detected_title = raw_list[0]["detected_banner_title"]
                    parsed_models.append({
                        "sequence_order": seq,
                        "version_code": v_code,
                        "display_label": base_stem or f"نموذج {str(num_hint).zfill(2)}",
                        "source_file_name": fname,
                        "source_sheet_name": s_name,
                        "questions": raw_list[0]["questions"],
                    })
                    seq += 1

        if not file_produced_any_model:
            rejected_files.append({
                "file_name": fname,
                "code": "ERR_UNSUPPORTED_FILE_SCHEMA",
                "message": (
                    f"الملف «{fname}» لا يطابق هيكل نماذج الاختبارات المعتمد في النظام "
                    f"(لم يتم العثور على عمود «نص السؤال» وأعمدة الإجابة/الخيارات). "
                    f"يرجى استخدام قالب النظام أو التحقق من عناوين الأعمدة."
                ),
            })

    # Ensure unique auto-generated codes if multiple files lacked distinct numbers
    used_auto = set()
    for idx, m in enumerate(parsed_models, start=start_sequence):
        m["sequence_order"] = idx
        if m["version_code"] in used_auto:
            m["version_code"] = f"M{str(idx).zfill(2)}"
        used_auto.add(m["version_code"])

    report = validate_and_audit_models(
        parsed_models,
        expected_total_marks=expected_total_marks,
        existing_version_codes=existing_version_codes,
        existing_content_fingerprints=existing_content_fingerprints,
    )

    if rejected_files:
        for rf in rejected_files:
            report["global_errors"].append({
                "code": rf["code"],
                "file_name": rf["file_name"],
                "message": rf["message"],
            })
        report["total_errors"] += len(rejected_files)
        report["can_commit"] = False

    return {
        "models": parsed_models,
        "available_sheets": available_sheets,
        "detected_headers": first_headers,
        "detected_column_map": first_col_map,
        "detected_title": detected_title,
        "auto_detected_notices": auto_detected_notices,
        "rejected_files": rejected_files,
        "validation_report": report,
    }


def parse_ministry_package_entries(
    entries: list,
    custom_column_map: dict = None,
    expected_total_marks: float = None,
    existing_version_codes: set = None,
    existing_content_fingerprints: dict = None,
    start_sequence: int = 1,
) -> dict:
    """
    Parses a full Ministry PAT package from `(relative_path, raw_bytes)` entries
    (either unpacked from a `.zip` archive or uploaded via browser folder selection).

    For every PAT folder:
    - Reads its `.xls` / `.xlsx` sheet using the unified Excel pipeline.
    - Merges external positional question images (`TFQ/Qxx-ans-mark-.png`, `MCQ/Qxx-ans-mark-.png`),
      reference figures/maps (`الخريطةX.PNG`), and standalone essay/memorization images (`الحفظ X.PNG`).
    - Runs the exact same strict validation & audit pipeline (`validate_and_audit_models`).
    """
    from exams.services.ministry_package import (
        group_entries_into_pat_bundles,
        merge_external_assets_into_questions,
    )

    bundles, shared_aux_assets, pack_errors = group_entries_into_pat_bundles(entries)
    if pack_errors or not bundles:
        rejected = [{"file_name": "الحزمة المرفوعة", "code": "ERR_EMPTY_PACKAGE", "message": e} for e in (pack_errors or ["الحزمة فارغة."])]
        report = validate_and_audit_models([], expected_total_marks=expected_total_marks, existing_version_codes=existing_version_codes)
        for rf in rejected:
            report["global_errors"].append(rf)
        report["total_errors"] += len(rejected)
        report["can_commit"] = False
        return {
            "models": [],
            "available_sheets": [],
            "detected_headers": [],
            "detected_column_map": {},
            "detected_title": "",
            "auto_detected_notices": [],
            "rejected_files": rejected,
            "validation_report": report,
        }

    parsed_models = []
    rejected_files = []
    first_headers = []
    first_col_map = {}
    detected_title = ""
    total_tfq_imgs = 0
    total_mcq_imgs = 0
    total_direct_atts = 0
    total_maps = 0
    total_essays = 0
    total_unmatched = 0
    skipped_bundles = []

    seq = start_sequence
    for bundle in bundles:
        excel_qs = []
        chosen_name = ""

        # Case A: Bundle has an Excel file (Excel-only OR Hybrid Excel + Images)
        if bundle.excel_bytes is not None and bundle.excel_file_name:
            try:
                xlsx_bytes = _ensure_xlsx_bytes(bundle.excel_file_name, bundle.excel_bytes)
                wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), data_only=True)
            except Exception as exc:
                rejected_files.append({
                    "file_name": f"{bundle.pat_label}/{bundle.excel_file_name}",
                    "code": "ERR_CORRUPT_EXCEL",
                    "message": f"تعذر قراءة ملف النموذج «{bundle.pat_label}/{bundle.excel_file_name}»: {exc}",
                })
                continue

            chosen_ws = None
            chosen_idx = 1
            for s_idx, s_name in enumerate(wb.sheetnames, start=1):
                ws = wb[s_name]
                if not ws.max_row or ws.max_row < 2:
                    continue
                h_row = _find_header_row(ws)
                hdrs = [ws.cell(row=h_row, column=c).value for c in range(1, (ws.max_column or 1) + 1)]
                cmap = _detect_columns(hdrs, custom_column_map)
                if _is_valid_exam_schema(cmap):
                    chosen_ws = ws
                    chosen_name = s_name
                    chosen_idx = s_idx
                    break

            if chosen_ws is None and not bundle.positional_images:
                rejected_files.append({
                    "file_name": f"{bundle.pat_label}/{bundle.excel_file_name}",
                    "code": "ERR_UNSUPPORTED_FILE_SCHEMA",
                    "message": (
                        f"الملف «{bundle.pat_label}/{bundle.excel_file_name}» لا يطابق هيكل نماذج الاختبارات "
                        f"(لم يتم العثور على عمود «نص السؤال» وأعمدة الإجابة/الخيارات)."
                    ),
                })
                continue

            if chosen_ws is not None:
                images_map = _extract_embedded_images(chosen_ws, xlsx_bytes, chosen_idx)
                raw_list, hdrs, cmap = _parse_single_table(
                    chosen_ws, bundle.excel_file_name, chosen_name, images_map, custom_column_map, False
                )
                if hdrs and not first_headers:
                    first_headers = hdrs
                    first_col_map = cmap
                excel_qs = raw_list[0]["questions"] if raw_list else []
                if raw_list and raw_list[0].get("detected_banner_title") and not detected_title:
                    detected_title = raw_list[0]["detected_banner_title"]

        # Case B: Image-Only model (no Excel file, e.g. Calculus & Algebra models 2..30)
        elif not bundle.positional_images and not bundle.essay_prompts:
            skipped_bundles.append(bundle.pat_label)
            continue

        merged_qs, unmatched_imgs, asset_stats = merge_external_assets_into_questions(excel_qs, bundle)
        total_tfq_imgs += asset_stats["positional_tfq_merged"]
        total_mcq_imgs += asset_stats["positional_mcq_merged"]
        total_direct_atts += asset_stats["direct_attachments_linked"] + asset_stats["excel_col_images_linked"]
        total_maps += asset_stats["reference_figures_linked"]
        total_essays += asset_stats["essay_prompts_added"]
        total_unmatched += asset_stats["unmatched_images_count"]

        v_code = f"M{str(bundle.pat_number).zfill(2)}"
        display_label = f"نموذج {str(bundle.pat_number).zfill(2)}"
        source_display = (
            f"{bundle.pat_label}/{bundle.excel_file_name}"
            if bundle.excel_file_name
            else f"{bundle.pat_label} (نماذج مصوّرة)"
        )
        parsed_models.append({
            "sequence_order": seq,
            "version_code": v_code,
            "display_label": display_label,
            "source_file_name": source_display,
            "source_sheet_name": chosen_name or ("صور" if not bundle.excel_file_name else ""),
            "questions": merged_qs,
            "unmatched_images": unmatched_imgs,
            "merged_assets_summary": asset_stats,
        })
        seq += 1

    # Ensure unique codes even if two folders shared a fallback number
    used_codes = set()
    for idx, m in enumerate(parsed_models, start=start_sequence):
        m["sequence_order"] = idx
        if m["version_code"] in used_codes:
            m["version_code"] = f"M{str(idx).zfill(2)}"
        used_codes.add(m["version_code"])

    report = validate_and_audit_models(
        parsed_models,
        expected_total_marks=expected_total_marks,
        existing_version_codes=existing_version_codes,
        existing_content_fingerprints=existing_content_fingerprints,
    )

    # Surface unmatched images explicitly as model warnings (Zero Silent Drops!)
    for m in parsed_models:
        u_list = m.get("unmatched_images") or []
        if u_list:
            m["warnings"].append({
                "code": "WARN_UNMATCHED_IMAGES",
                "message": f"توجد ({len(u_list)}) صورة غير مربوطة تلقائياً في النموذج ({m['version_code']}): {', '.join(u['file_name'] for u in u_list[:5])}. افتح المعاينة لربطها يدوياً بسؤال أو إضافتها كمقالي.",
            })
            if m["status"] == "valid":
                m["status"] = "warning"
            report["total_warnings"] += 1

    if rejected_files:
        for rf in rejected_files:
            report["global_errors"].append(rf)
        report["total_errors"] += len(rejected_files)
        report["can_commit"] = False

    notices = []
    if parsed_models:
        parts = [f"تمت قراءة حزمة الوزارة بنجاح: ({len(parsed_models)}) نموذجاً مرتباً تسلسلياً"]
        extras = []
        if total_tfq_imgs + total_mcq_imgs > 0:
            extras.append(f"دمج ({total_tfq_imgs + total_mcq_imgs}) سؤالاً مصوّراً (TF/MCQ) في مواضعها الدقيقة")
        if total_direct_atts > 0:
            extras.append(f"ربط ({total_direct_atts}) صورة مرفقة بأسئلتها في Excel")
        if total_maps > 0:
            extras.append(f"ربط ({total_maps}) خريطة/شكل مرجعي بأسئلتها")
        if total_essays > 0:
            extras.append(f"إضافة ({total_essays}) سؤال حفظ/مقالي مصوّر")
        if shared_aux_assets:
            extras.append(f"فصل ({len(shared_aux_assets)}) صورة ثوابت/مرفقات عامة")
        if total_unmatched > 0:
            extras.append(f"وجود ({total_unmatched}) صورة غير مربوطة جاهزة للربط اليدوي من المعاينة")
        if extras:
            parts.append("مع " + " و".join(extras))
        notices.append(" — ".join(parts) + ".")
    if skipped_bundles:
        notices.append(
            f"تم تجاهل ({len(skipped_bundles)}) مجلد لأنه لا يحتوي ملف Excel أو أسئلة مصوّرة مطابقة للنمط: {', '.join(skipped_bundles[:10])}."
        )

    staged_shared_aux = []
    if shared_aux_assets:
        from exams.services.excel_reader import save_staged_image
        for asset in shared_aux_assets:
            ext = asset.file_name.rsplit(".", 1)[-1].lower() if "." in asset.file_name else "png"
            staged_shared_aux.append({
                "role": asset.role,
                "file_name": asset.file_name,
                "image": save_staged_image(asset.raw_bytes, ext),
            })

    return {
        "models": parsed_models,
        "available_sheets": [],
        "detected_headers": first_headers,
        "detected_column_map": first_col_map,
        "detected_title": detected_title,
        "auto_detected_notices": notices,
        "rejected_files": rejected_files,
        "shared_auxiliary_assets": staged_shared_aux,
        "validation_report": report,
    }


def build_ready_models_template_xlsx(mode: str = "single") -> bytes:
    """
    Generates an official, styled RTL Arabic Excel template for Ready-Made Exam Models.
    mode='single': 1 sheet (for separate files upload)
    mode='multi_sheet': 3 sheets ('نموذج 01', 'نموذج 02', 'نموذج 03')
    """
    wb = openpyxl.Workbook()
    # Remove default sheet
    wb.remove(wb.active)

    headers = [
        "رقم السؤال",
        "رأس السؤال",
        "نوع السؤال",
        "نص السؤال",
        "أ",
        "ب",
        "ج",
        "د",
        "الإجابة الصحيحة",
        "الدرجة",
    ]

    sample_rows = [
        [1, "أولاً: ضع علامة (صح) أو (خطأ)", "صح وخطأ", "سورة الفاتحة تُسمى أمّ الكتاب وعدد آياتها سبع آيات.", "صح", "خطأ", "", "", "صح", 1],
        [2, "أولاً: ضع علامة (صح) أو (خطأ)", "صح وخطأ", "نزل القرآن الكريم جملة واحدة على قلب النبي ﷺ دون تنجيم.", "صح", "خطأ", "", "", "خطأ", 1],
        [3, "ثانياً: اختر الإجابة الصحيحة", "اختيار واحد", "قال تعالى: ﴿إِنَّا أَعْطَيْنَاكَ الْكَوْثَرَ﴾ — ما المقصود بالكوثر؟", "نهر في الجنة", "جبل في مكة", "بئر زمزم", "غار حراء", "أ", 2],
        [4, "ثانياً: اختر الإجابة الصحيحة", "اختيار واحد", "ما هي أطول سورة في القرآن الكريم؟", "سورة آل عمران", "سورة البقرة", "سورة النساء", "سورة الأعراف", "ب", 2],
    ]

    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_font = Font(name="Arial", size=11, bold=True, color="FFFFFF")
    cell_font = Font(name="Arial", size=11)
    thin = Side(border_style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    sheet_titles = ["نموذج 01", "نموذج 02", "نموذج 03"] if mode == "multi_sheet" else ["نموذج 01"]
    col_widths = [13, 28, 16, 48, 22, 22, 22, 22, 18, 11]

    for s_title in sheet_titles:
        ws = wb.create_sheet(title=s_title)
        ws.views.sheetView[0].rightToLeft = True
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            c = ws.cell(row=1, column=col_idx)
            c.fill = header_fill
            c.font = header_font
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = border
            ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = col_widths[col_idx - 1]
        ws.row_dimensions[1].height = 28

        for r_idx, row_data in enumerate(sample_rows, start=2):
            ws.append(row_data)
            ws.row_dimensions[r_idx].height = 24
            for col_idx in range(1, len(headers) + 1):
                c = ws.cell(row=r_idx, column=col_idx)
                c.font = cell_font
                c.border = border
                c.alignment = Alignment(horizontal="right" if col_idx in (2, 4, 5, 6, 7, 8) else "center", vertical="center", wrap_text=True)

    # Add a clear Arabic Instructions Sheet for supervisors (auto-ignored by Strict Schema Gate during import!)
    guide_ws = wb.create_sheet(title="تعليمات الصور والتجهيز")
    guide_ws.views.sheetView[0].rightToLeft = True
    guide_rows = [
        ["البند", "التفاصيل والأمثلة العملية"],
        ["1. ربط صورة بسؤال مكتوب في الإكسل (3 طرق مرنة)", "أ) وضع الصورة مباشرة داخل خلية السؤال في ملف .xlsx.\nب) إضافة عمود اختياري باسم «صورة السؤال» وكتابة اسم الملف فيه (مثل: fig12.png) مع وضع الصورة داخل مجلد الصور.\nج) تسمية ملف الصورة في مجلد الصور برقم السؤال فقط: Q12.png أو شكل 12.png أو صورة 12.png (تُربط تلقائياً فوق السؤال رقم 12 مع إبقاء نصّه وخياراته)."],
        ["2. سؤال مصوّر كامل (معادلات / رياضيات / علوم)", "تسمية الصورة بالصيغة الوزارية: Q<رقم السؤال>-<الإجابة الصحيحة>-<الدرجة>-.png\nمثال: Q35-3-3-.PNG تعني: السؤال رقم 35، الإجابة الصحيحة رقم 3، الدرجة 3 درجات. (يُدرج في موضعه الدقيق وتُحفظ خيارات OMR تلقائياً)."],
        ["3. خريطة أو شكل مشترك لأكثر من سؤال (مثل الاجتماعيات)", "تسمية الصورة باسم يحتوي «خريطة» أو «شكل» (مثل: الخريطة 8.PNG) داخل مجلد النموذج؛ يربطها النظام بأول سؤال يذكر الخريطة مع ترويسة «تأمل الخريطة التالية ثم أجب عن السؤالين...»."],
        ["4. سؤال حفظ أو مقالي مصوّر (مثل القرآن الكريم)", "تسمية الصورة باسم يحتوي: حفظ، تلاوة، تسميع، مقالي، تعبير، إنشاء، خط، إملاء (مثل: الحفظ 22.PNG)؛ يُضاف تلقائياً في نهاية النموذج."],
        ["5. صور الثوابت العامة (مثل الفيزياء)", "تسميتها باسم يحتوي «ثوابت» أو «قوانين» أو «معطيات» وتُوضع في جذر المجلد فتُفصل عن الأسئلة تلقائياً."],
        ["6. الربط اليدوي قبل الحفظ", "أي صورة باسم غير معروف تظهر في صندوق «صور غير مربوطة» داخل شاشة المعاينة ليربطها الموظف يدوياً بأي سؤال أو يضيفها كمقالي بضغطة زر."],
    ]
    guide_ws.column_dimensions["A"].width = 40
    guide_ws.column_dimensions["B"].width = 88
    for r_i, r_vals in enumerate(guide_rows, start=1):
        guide_ws.append(r_vals)
        guide_ws.row_dimensions[r_i].height = 28 if r_i == 1 else 54
        for c_i in (1, 2):
            cell = guide_ws.cell(row=r_i, column=c_i)
            cell.border = border
            if r_i == 1:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.font = Font(name="Arial", size=11, bold=(c_i == 1))
                cell.alignment = Alignment(horizontal="right", vertical="center", wrap_text=True)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
