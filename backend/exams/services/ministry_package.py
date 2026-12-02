"""
Ministry PAT Exam Package Unpacker & External Asset Merger.

Cleanly handles real Ministry / Control exam delivery packages across all subjects:
- Accepts either a `.zip` archive OR a flat list of `(relative_path, raw_bytes)` from browser Folder Upload.
- Cleans hidden Windows BiDi/RTL control characters (e.g. `\u200f\u200fPAT 6` -> `PAT 6`) and ignores OS/Office temp files.
- Groups files per model folder (`PAT 1`, `PAT 2`, ..., `PAT 25`, or any subfolder containing an Excel model).
- Classifies external image assets per PAT:
  1. Positional Image Questions (e.g. Science `الصور/TFQ/Q8-1-1-.png`, `الصور/MCQ/Q24-2-2-.png`):
     decoded via regex `Q<number>-<answer>-<mark>-.<ext>` and inserted at exact `order_index = number`!
  2. Reference Figure / Map Images (e.g. Social Studies `الصور/الخريطة7.PNG`):
     automatically linked to the first question referencing a map/figure (`خريطة` / `الشكل` / `الرقم (1)`).
  3. Standalone Essay / Memorization Prompt Images (e.g. Quran `الحفظ 22.PNG`):
     automatically appended as an Essay question (`سؤال الحفظ — يُكتب خلف ورقة الأسئلة`) with exact remaining mark.
"""

from __future__ import annotations

import io
import os
import re
import zipfile
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from exams.services.excel_reader import save_staged_image

ARABIC_DIGITS_TRANS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
BIDI_CONTROL_RE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")

EXCEL_EXTENSIONS = (".xls", ".xlsx", ".xlsm")
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")

# Matches Ministry positional question images:
# e.g., Q24-2-2-.png, Q8-1-1-.png, Q27-4-2-.PNG, Q12_3_2.png
MINISTRY_IMG_QUESTION_RE = re.compile(
    r"^[Qq]\s*(\d+)\s*[-_]\s*(\d+)\s*[-_]\s*(\d+(?:\.\d+)?)\s*[-_]?\.[A-Za-z0-9]+$"
)


def clean_path_segment(segment: str) -> str:
    """Strips invisible RTL/LTR control marks and extra whitespace from a path segment."""
    if not segment:
        return ""
    cleaned = BIDI_CONTROL_RE.sub("", segment).strip()
    return cleaned


def is_ignored_system_file(rel_path: str) -> bool:
    """Skips macOS metadata, Windows thumbnails, and MS Office lock files (`~$...`)."""
    norm = rel_path.replace("\\", "/")
    parts = [clean_path_segment(p) for p in norm.split("/") if p]
    if not parts:
        return True
    if any(p == "__MACOSX" or p.startswith(".") for p in parts):
        return True
    fname = parts[-1]
    if fname.startswith("~$") or fname.lower() in ("thumbs.db", "desktop.ini"):
        return True
    return False


def natural_pat_sort_key(text: str):
    """Natural sort key so PAT 1, PAT 2, ..., PAT 10, ..., PAT 25 stay strictly ordered."""
    s = clean_path_segment(text).translate(ARABIC_DIGITS_TRANS)
    return [int(tok) if tok.isdigit() else tok.lower() for tok in re.split(r"(\d+)", s)]


def extract_pat_number(label: str, fallback: int) -> int:
    """Extracts the model number from a folder or filename like `PAT 7` or `PAT23`."""
    cleaned = clean_path_segment(label).translate(ARABIC_DIGITS_TRANS)
    m = re.search(r"PAT\s*[-_#]?\s*(\d+)", cleaned, flags=re.IGNORECASE)
    if m:
        return int(m.group(1))
    nums = re.findall(r"\d+", cleaned)
    if nums:
        val = int(nums[-1])
        if 1 <= val <= 999:
            return val
    return fallback


@dataclass
class PositionalImageQuestion:
    """External image representing a complete question at a fixed question number."""

    question_number: int
    correct_choice_1based: int
    mark: float
    question_type: str  # "True/False" | "Single Choice"
    file_name: str
    raw_bytes: bytes


@dataclass
class ExternalAssetFile:
    """External non-positional image (e.g. Map or Quran Memorization prompt)."""

    role: str  # "map_figure" | "essay_prompt" | "auxiliary"
    file_name: str
    rel_path: str
    raw_bytes: bytes


@dataclass
class PATModelBundle:
    """All files belonging to a single Ministry exam model (`PAT X`)."""

    folder_key: str
    pat_label: str
    pat_number: int
    excel_file_name: str
    excel_bytes: bytes
    positional_images: List[PositionalImageQuestion] = field(default_factory=list)
    reference_figures: List[ExternalAssetFile] = field(default_factory=list)
    essay_prompts: List[ExternalAssetFile] = field(default_factory=list)


def _decode_zip_filename(info: zipfile.ZipInfo) -> str:
    """
    Properly decodes Arabic filenames inside Windows-created ZIP archives
    (supports UTF-8 flag bit 11 as well as legacy Windows CP1256 / CP720 / CP437 fallbacks).
    """
    raw_name = info.filename
    if info.flag_bits & 0x800:
        return raw_name
    try:
        raw_bytes = raw_name.encode("cp437")
    except UnicodeEncodeError:
        return raw_name
    for enc in ("utf-8", "cp1256", "cp720", "iso-8859-6"):
        try:
            return raw_bytes.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw_name


def unpack_zip_to_entries(zip_bytes: bytes) -> List[Tuple[str, bytes]]:
    """Extracts all non-system files from a ZIP archive into `(relative_path, raw_bytes)` tuples."""
    entries: List[Tuple[str, bytes]] = []
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            rel_path = _decode_zip_filename(info).replace("\\", "/")
            if is_ignored_system_file(rel_path):
                continue
            entries.append((rel_path, zf.read(info)))
    return entries


def _classify_external_image(rel_path: str, fname: str, raw_bytes: bytes):
    """
    Classifies an external image inside a PAT folder into:
    - PositionalImageQuestion (when filename matches `Q<num>-<ans>-<mark>-.<ext>`)
    - ExternalAssetFile with role `essay_prompt` (e.g. `الحفظ 22.PNG`, `مقال`)
    - ExternalAssetFile with role `map_figure` (e.g. `الخريطة7.PNG`, `شكل`, `رسم`, or generic figure)
    """
    clean_fname = clean_path_segment(fname)
    norm_rel = clean_path_segment(rel_path).replace("\\", "/").lower()

    m = MINISTRY_IMG_QUESTION_RE.match(clean_fname)
    if m:
        q_num = int(m.group(1))
        ans_1based = int(m.group(2))
        mark_val = float(m.group(3))
        is_tf = ("/tfq/" in f"/{norm_rel}") or (mark_val <= 1.0 and ans_1based in (1, 2) and q_num <= 20)
        q_type = "True/False" if is_tf else "Single Choice"
        return PositionalImageQuestion(
            question_number=q_num,
            correct_choice_1based=ans_1based,
            mark=mark_val,
            question_type=q_type,
            file_name=clean_fname,
            raw_bytes=raw_bytes,
        )

    low_name = clean_fname.lower()
    if any(k in low_name for k in ("حفظ", "تلاو", "تسميع", "مقال", "تعبير", "إنشاء", "انشاء", "essay", "memo")):
        return ExternalAssetFile(role="essay_prompt", file_name=clean_fname, rel_path=rel_path, raw_bytes=raw_bytes)

    return ExternalAssetFile(role="map_figure", file_name=clean_fname, rel_path=rel_path, raw_bytes=raw_bytes)


def group_entries_into_pat_bundles(entries: List[Tuple[str, bytes]]) -> Tuple[List[PATModelBundle], List[str]]:
    """
    Groups uploaded `(relative_path, raw_bytes)` entries (from ZIP or browser folder selection)
    into ordered `PATModelBundle` objects.

    Each Excel file's parent directory defines one model bundle; all images inside that directory
    or its subdirectories (e.g. `الصور/`, `الصور/MCQ/`, `الصور/TFQ/`) attach automatically to that model.
    """
    clean_entries: List[Tuple[str, str, bytes]] = []  # (norm_dir, fname, bytes)
    for raw_path, raw_bytes in entries:
        if is_ignored_system_file(raw_path):
            continue
        norm_path = raw_path.replace("\\", "/").strip("/")
        dir_part = os.path.dirname(norm_path)
        fname = clean_path_segment(os.path.basename(norm_path))
        if not fname:
            continue
        clean_entries.append((dir_part, fname, raw_bytes))

    # Locate all Excel files (each Excel file anchors one PAT model directory)
    excel_anchors: Dict[str, Tuple[str, bytes]] = {}
    for dir_part, fname, raw_bytes in clean_entries:
        if fname.lower().endswith(EXCEL_EXTENSIONS):
            if dir_part not in excel_anchors:
                excel_anchors[dir_part] = (fname, raw_bytes)

    if not excel_anchors:
        return [], ["لم يتم العثور على أي ملف Excel (.xls أو .xlsx) داخل الحزمة أو المجلد المرفوع."]

    # Sort anchor directories naturally (longest path matching first when attaching images)
    sorted_anchor_dirs = sorted(excel_anchors.keys(), key=natural_pat_sort_key)
    anchor_dirs_by_depth = sorted(excel_anchors.keys(), key=lambda d: len(d), reverse=True)

    bundles_by_dir: Dict[str, PATModelBundle] = {}
    for idx, d in enumerate(sorted_anchor_dirs, start=1):
        fname, fbytes = excel_anchors[d]
        folder_name = clean_path_segment(os.path.basename(d)) if d else os.path.splitext(fname)[0]
        pat_num = extract_pat_number(folder_name, extract_pat_number(os.path.splitext(fname)[0], idx))
        pat_label = folder_name or f"PAT {pat_num}"
        bundles_by_dir[d] = PATModelBundle(
            folder_key=d or fname,
            pat_label=pat_label,
            pat_number=pat_num,
            excel_file_name=fname,
            excel_bytes=fbytes,
        )

    # Attach every external image to its nearest owning PAT directory
    for dir_part, fname, raw_bytes in clean_entries:
        if not fname.lower().endswith(IMAGE_EXTENSIONS):
            continue
        owner_dir = None
        for anc in anchor_dirs_by_depth:
            if anc == "":
                owner_dir = anc
                break
            if dir_part == anc or dir_part.startswith(anc + "/"):
                owner_dir = anc
                break
        if owner_dir is None:
            continue

        bundle = bundles_by_dir[owner_dir]
        rel_inside = os.path.relpath(f"{dir_part}/{fname}" if dir_part else fname, owner_dir or ".")
        asset = _classify_external_image(rel_inside, fname, raw_bytes)
        if isinstance(asset, PositionalImageQuestion):
            bundle.positional_images.append(asset)
        elif asset.role == "essay_prompt":
            bundle.essay_prompts.append(asset)
        else:
            bundle.reference_figures.append(asset)

    # Sort positional images inside each bundle by question_number
    ordered_bundles = sorted(bundles_by_dir.values(), key=lambda b: (b.pat_number, natural_pat_sort_key(b.pat_label)))
    for b in ordered_bundles:
        b.positional_images.sort(key=lambda p: p.question_number)
        b.reference_figures.sort(key=lambda a: natural_pat_sort_key(a.file_name))
        b.essay_prompts.sort(key=lambda a: natural_pat_sort_key(a.file_name))

    return ordered_bundles, []


def merge_external_assets_into_questions(
    excel_questions: List[dict],
    bundle: PATModelBundle,
) -> Tuple[List[dict], Dict[str, int]]:
    """
    Merges external PAT images cleanly into parsed Excel questions while preserving 100% Zero-Mix order:

    1. Positional Image Questions (`TFQ`/`MCQ` e.g. `Q24-2-2-.png`):
       Placed at their exact 1-based slot (`order_index = question_number`), shifting remaining Excel
       questions sequentially around the fixed slots so total questions and OMR numbering align 100%.
    2. Reference Figures / Maps (e.g. `الخريطة7.PNG`):
       Attached to the first question whose text mentions a map/figure (`خريط`, `شكل`, `مقابل`, `الرقم (1)`),
       or to the first question referencing `(1)` near the end of the paper.
    3. Standalone Essay Prompts (e.g. Quran `الحفظ 22.PNG`):
       Appended at the end of the model as an Essay question (with auto-balanced mark: `80 - sum` if in [1..10], else 4.0).
    """
    stats = {
        "positional_tfq_merged": 0,
        "positional_mcq_merged": 0,
        "reference_figures_linked": 0,
        "essay_prompts_added": 0,
    }

    # --- Step 1: Positional Slot-Aware Merge (Science TFQ + MCQ images) ---
    if bundle.positional_images:
        tf_excel = [q for q in excel_questions if q.get("question_type") == "True/False"]
        mcq_excel = [q for q in excel_questions if q.get("question_type") != "True/False"]

        tf_section = tf_excel[0].get("section_header", "") if tf_excel else ""
        mcq_section = mcq_excel[0].get("section_header", "") if mcq_excel else ""

        tf_imgs = {p.question_number: p for p in bundle.positional_images if p.question_type == "True/False"}
        mcq_imgs = {p.question_number: p for p in bundle.positional_images if p.question_type != "True/False"}

        total_tf_slots = len(tf_excel) + len(tf_imgs)
        total_mcq_slots = len(mcq_excel) + len(mcq_imgs)
        total_slots = total_tf_slots + total_mcq_slots

        def _build_image_question_dict(p: PositionalImageQuestion, slot_idx: int, section_hdr: str) -> dict:
            staged_url = save_staged_image(p.raw_bytes, os.path.splitext(p.file_name)[1].lstrip(".") or "png")
            correct_0based = max(0, p.correct_choice_1based - 1)
            if p.question_type == "True/False":
                opts = [
                    {"order_index": 0, "text": "صح", "image": None, "is_true": correct_0based == 0},
                    {"order_index": 1, "text": "خطأ", "image": None, "is_true": correct_0based == 1},
                ]
                stats["positional_tfq_merged"] += 1
            else:
                opts = [
                    {"order_index": i, "text": str(i + 1), "image": None, "is_true": i == correct_0based}
                    for i in range(4)
                ]
                stats["positional_mcq_merged"] += 1

            return {
                "excel_row": 0,
                "raw_question_number": slot_idx,
                "order_index": slot_idx,
                "section_header": section_hdr,
                "question_type": p.question_type,
                "content": "",  # Question stem & options are rendered directly inside the image
                "image": staged_url,
                "options": opts,
                "correct_option_index": correct_0based,
                "correct_answer_raw": str(p.correct_choice_1based),
                "answer_text": "",
                "mark": round(p.mark, 2),
                "source_image_name": p.file_name,
                "errors": [],
                "warnings": [],
            }

        merged: List[dict] = []
        tf_iter = iter(tf_excel)
        mcq_iter = iter(mcq_excel)

        for slot in range(1, total_tf_slots + 1):
            if slot in tf_imgs:
                merged.append(_build_image_question_dict(tf_imgs[slot], slot, tf_section))
            else:
                q_item = next(tf_iter, None)
                if q_item is not None:
                    q_item["order_index"] = slot
                    merged.append(q_item)
        # Safety: flush any remaining TF items if numbering exceeded expected range
        for leftover in tf_iter:
            merged.append(leftover)

        for slot in range(total_tf_slots + 1, total_slots + 1):
            if slot in mcq_imgs:
                merged.append(_build_image_question_dict(mcq_imgs[slot], slot, mcq_section))
            else:
                q_item = next(mcq_iter, None)
                if q_item is not None:
                    q_item["order_index"] = slot
                    merged.append(q_item)
        for leftover in mcq_iter:
            merged.append(leftover)

        # Also handle any positional image whose Q-number fell outside expected range
        used_nums = set(range(1, total_slots + 1))
        for p in bundle.positional_images:
            if p.question_number not in used_nums:
                merged.append(_build_image_question_dict(p, len(merged) + 1, mcq_section))

        questions = merged
    else:
        questions = list(excel_questions)

    # --- Step 2: Link Reference Figures / Maps (e.g. Social Studies Map) ---
    for fig in bundle.reference_figures:
        staged_url = save_staged_image(fig.raw_bytes, os.path.splitext(fig.file_name)[1].lstrip(".") or "png")
        target_q = None
        # Prefer first question without an image that explicitly mentions a map/figure
        for q in questions:
            if q.get("image"):
                continue
            txt = q.get("content") or ""
            if any(k in txt for k in ("خريط", "الشكل", "الرسم", "الصورة المقابلة", "الجدول المقابل")):
                target_q = q
                break
        # Fallback: attach to last question without an image
        if target_q is None:
            for q in reversed(questions):
                if not q.get("image"):
                    target_q = q
                    break
        if target_q is not None:
            target_q["image"] = staged_url
            target_q["source_image_name"] = fig.file_name
            stats["reference_figures_linked"] += 1

    # --- Step 3: Append Standalone Essay / Memorization Prompts (e.g. Quran الحفظ) ---
    if bundle.essay_prompts:
        current_marks = sum(float(q.get("mark") or 0) for q in questions)
        # In Yemeni Ministry exams (80 marks total), Quran has 76 objective + 4 memorization = 80
        gap_to_80 = round(80.0 - current_marks, 2)
        per_essay_mark = (
            round(gap_to_80 / len(bundle.essay_prompts), 2)
            if (0.5 <= gap_to_80 <= 20.0)
            else 4.0
        )

        for ep in bundle.essay_prompts:
            staged_url = save_staged_image(ep.raw_bytes, os.path.splitext(ep.file_name)[1].lstrip(".") or "png")
            next_idx = len(questions) + 1
            is_hifz = "حفظ" in ep.file_name
            questions.append({
                "excel_row": 0,
                "raw_question_number": next_idx,
                "order_index": next_idx,
                "section_header": "سؤال الحفظ (يُكتب خلف ورقة الأسئلة):" if is_hifz else "سؤال مقالي:",
                "question_type": "Essay",
                "content": "أجب عن سؤال الحفظ الموضح في الصورة التالية (خلف ورقة الأسئلة):" if is_hifz else "أجب عن السؤال المقالي الموضح في الصورة:",
                "image": staged_url,
                "options": [],
                "correct_option_index": None,
                "correct_answer_raw": "",
                "answer_text": "سؤال حفظ مقالي يُصحح يدوياً خلف ورقة الأسئلة.",
                "mark": per_essay_mark,
                "source_image_name": ep.file_name,
                "errors": [],
                "warnings": [],
            })
            stats["essay_prompts_added"] += 1

    # Normalize final 1..N order_index and deduplicate repeated consecutive section_header labels cleanly
    prev_sec = ""
    for idx, q in enumerate(questions, start=1):
        q["order_index"] = idx
        sec = (q.get("section_header") or "").strip()
        if sec and sec == prev_sec:
            q["section_header"] = ""
        elif sec:
            prev_sec = sec

    return questions, stats
