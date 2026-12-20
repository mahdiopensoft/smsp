"""
Ministry PAT Exam Package Unpacker & External Asset Merger (Grade 9 + Grade 12).

Cleanly handles ALL real Ministry / Control exam delivery packages across every subject:
- Accepts either a `.zip` archive OR a flat list of `(relative_path, raw_bytes)` from browser Folder Upload.
- Cleans hidden Windows BiDi/RTL control characters (e.g. `\u200f\u200fPAT 6` / `PT25`) and ignores OS/Office temp files.
- Supports BOTH:
  A. Excel + Optional Images models (Social Studies, Islamic, Quran, Science, Biology, Chemistry, Physics)
  B. Image-Only models with NO Excel file (Calculus & Algebra models 2..30 with `T AND F/` + `MCQ/` folders!)
- Handles ALL Ministry folder naming conventions:
  - Model folders: `PAT 1..30`, `PT1..30`, or bare numeric folders `1..30`
  - True/False folders: `TFQ`, `T&F`, `T AND F`, `TF`
  - Multiple-choice folders: `MCQ`
  - Local MCQ numbering in Chemistry (`MCQ/Q1..Q30` auto-shifted to `21..50`!)
- Flexible image linking (Zero Silent Drops):
  1. Positional Image Questions: `Q<num>-<ans>-<mark>-.<ext>` -> inserted at exact slot `order_index`
  2. Direct Question Attachment by filename: `Q<num>.<ext>`, `شكل <num>.<ext>`, `صورة <num>.<ext>`, `F<num>.<ext>` -> attached onto Excel question #<num>
  3. Direct Question Attachment by Excel `صورة السؤال` column filename reference
  4. Shared Reference Figure / Map (e.g. `الخريطة 8.PNG` -> linked to first map question with shared header `تأمل الخريطة التالية ثم أجب عن السؤالين (49 - 50)`)
  5. Standalone Essay / Memorization Prompts (flexible keyword dictionary + structural marks-gap inference)
  6. Shared Root Auxiliary Constants (e.g. Physics `الثوابت سطرين.png`) separated cleanly
  7. Unrecognized images returned explicitly in `unmatched_images` for user review & one-click manual linking!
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

# 1. Full Positional Question Image: Q24-2-2-.png, Q35-3-3-.PNG, Q22-2-3.PNG, Q8-1-1-.JPG
MINISTRY_IMG_QUESTION_RE = re.compile(
    r"^[Qq]\s*(\d+)\s*[-_]\s*(\d+)\s*[-_]\s*(\d+(?:\.\d+)?)\s*[-_]?\.[A-Za-z0-9]+$"
)

# 2. Direct Attachment Image for an existing Excel Question #:
#    e.g., Q12.png, F12.png, S12.png, Fig12.png, شكل 12.png, صورة 12.png, سؤال 12.png
DIRECT_Q_ATTACH_RE = re.compile(
    r"^(?:[QqFfSs]|fig|figure|img|شكل|صورة|صوره|سؤال|س)\s*[-_ ]?\s*(\d+)\.[A-Za-z0-9]+$",
    flags=re.IGNORECASE,
)

# Flexible keyword dictionaries (extensible for future subjects)
ESSAY_KEYWORDS = (
    "حفظ", "تلاو", "تسميع", "مقال", "تعبير", "إنشاء", "انشاء", "إملاء", "املاء", "خط", "essay", "writing", "memo",
)
FIGURE_KEYWORDS = (
    "خريط", "شكل", "رسم", "جدول", "بيان", "مخطط", "map", "figure", "diagram", "chart",
)
CONSTANTS_KEYWORDS = (
    "ثوابت", "ثابت", "قوانين", "معطيات", "constants", "formulas",
)

TF_DIR_NAMES = {"tfq", "t&f", "t and f", "tf", "t_f", "t-f", "true_false", "صح وخطأ", "صح وخطا"}
MCQ_DIR_NAMES = {"mcq", "mcqs", "multiple_choice", "اختيار", "اختيار من متعدد"}
IMAGES_WRAPPER_NAMES = {"الصور", "صور", "images", "img", "pics"}

MODEL_FOLDER_RE = re.compile(r"^(?:(?:PAT|PT|MODEL|نموذج)\s*[-_#]?\s*)?(\d+)$", flags=re.IGNORECASE)


def clean_path_segment(segment: str) -> str:
    """Strips invisible RTL/LTR control marks and extra whitespace from a path segment."""
    if not segment:
        return ""
    return BIDI_CONTROL_RE.sub("", segment).strip()


def is_ignored_system_file(rel_path: str) -> bool:
    """Skips macOS metadata, Windows thumbnails, and MS Office/LibreOffice lock files."""
    norm = rel_path.replace("\\", "/")
    parts = [clean_path_segment(p) for p in norm.split("/") if p]
    if not parts:
        return True
    if any(p == "__MACOSX" or p.startswith(".") for p in parts):
        return True
    fname = parts[-1]
    if fname.startswith("~$") or fname.startswith(".~lock") or fname.lower() in ("thumbs.db", "desktop.ini"):
        return True
    return False


def natural_pat_sort_key(text: str):
    """Natural sort key so 1, 2, ..., 10, ..., 30 and PAT 1..PAT 30 stay strictly ordered."""
    s = clean_path_segment(text).translate(ARABIC_DIGITS_TRANS)
    return [int(tok) if tok.isdigit() else tok.lower() for tok in re.split(r"(\d+)", s)]


def extract_pat_number(label: str, fallback: int) -> int:
    """Extracts the model number from `PAT 7`, `PT25`, `21`, or a filename."""
    cleaned = clean_path_segment(label).translate(ARABIC_DIGITS_TRANS)
    m = re.search(r"(?:PAT|PT|MODEL|نموذج)\s*[-_#]?\s*(\d+)", cleaned, flags=re.IGNORECASE)
    if m:
        return int(m.group(1))
    if cleaned.isdigit():
        val = int(cleaned)
        if 1 <= val <= 999:
            return val
    nums = re.findall(r"\d+", cleaned)
    if nums:
        val = int(nums[-1])
        if 1 <= val <= 999:
            return val
    return fallback


def _is_tf_dir(segment: str) -> bool:
    return clean_path_segment(segment).lower() in TF_DIR_NAMES


def _is_mcq_dir(segment: str) -> bool:
    return clean_path_segment(segment).lower() in MCQ_DIR_NAMES


def _is_asset_sub_dir(segment: str) -> bool:
    low = clean_path_segment(segment).lower()
    return low in TF_DIR_NAMES or low in MCQ_DIR_NAMES or low in IMAGES_WRAPPER_NAMES


@dataclass
class PositionalImageQuestion:
    """External image representing a complete question at a fixed question number."""

    question_number: int
    correct_choice_1based: int
    mark: float
    question_type: str  # "True/False" | "Single Choice"
    file_name: str
    raw_bytes: bytes
    from_mcq_folder: bool = False
    from_tf_folder: bool = False


@dataclass
class DirectAttachmentImage:
    """External image attached onto an existing Excel question by number (e.g. `Q12.png`, `شكل 12.png`)."""

    target_question_number: int
    file_name: str
    raw_bytes: bytes


@dataclass
class ExternalAssetFile:
    """External non-positional image (Map/Figure, Essay Prompt, Constants, or Unmatched)."""

    role: str  # "map_figure" | "essay_prompt" | "constants" | "unmatched"
    file_name: str
    rel_path: str
    raw_bytes: bytes


@dataclass
class PATModelBundle:
    """All files belonging to a single Ministry exam model (Excel+Images OR Image-Only)."""

    folder_key: str
    pat_label: str
    pat_number: int
    excel_file_name: Optional[str] = None
    excel_bytes: Optional[bytes] = None
    positional_images: List[PositionalImageQuestion] = field(default_factory=list)
    direct_attachments: List[DirectAttachmentImage] = field(default_factory=list)
    reference_figures: List[ExternalAssetFile] = field(default_factory=list)
    essay_prompts: List[ExternalAssetFile] = field(default_factory=list)
    unmatched_assets: List[ExternalAssetFile] = field(default_factory=list)
    all_images_by_name: Dict[str, Tuple[str, bytes]] = field(default_factory=dict)


def _decode_zip_filename(info: zipfile.ZipInfo) -> str:
    """Properly decodes Arabic filenames inside Windows-created ZIP archives."""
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
    Classifies an external image inside a model folder into one of 5 strict categories:
    1. PositionalImageQuestion (`Q24-2-2-.png`, `Q35-3-3-.PNG`, `Q1-1-1-.JPG`)
    2. DirectAttachmentImage (`Q12.png`, `شكل 12.png`, `صورة 12.png`, `F12.png`)
    3. ExternalAssetFile(role="constants") (`الثوابت سطرين.png`)
    4. ExternalAssetFile(role="essay_prompt") (`الحفظ 22.PNG`, `مقال...`)
    5. ExternalAssetFile(role="map_figure") (`الخريطة 8.PNG`, `شكل...`)
    6. ExternalAssetFile(role="unmatched") (unknown filename -> never silently dropped!)
    """
    clean_fname = clean_path_segment(fname)
    norm_parts = [clean_path_segment(p).lower() for p in rel_path.replace("\\", "/").split("/") if p]
    parent_dirs = norm_parts[:-1]

    in_tf_dir = any(p in TF_DIR_NAMES for p in parent_dirs)
    in_mcq_dir = any(p in MCQ_DIR_NAMES for p in parent_dirs)

    # 1. Full Positional Question Image (Q<num>-<ans>-<mark>-.<ext>)
    m = MINISTRY_IMG_QUESTION_RE.match(clean_fname.translate(ARABIC_DIGITS_TRANS))
    if m:
        q_num = int(m.group(1))
        ans_1based = int(m.group(2))
        mark_val = float(m.group(3))
        if in_tf_dir:
            q_type = "True/False"
        elif in_mcq_dir:
            q_type = "Single Choice"
        else:
            q_type = "True/False" if (mark_val <= 1.0 and ans_1based in (1, 2) and q_num <= 20) else "Single Choice"
        return PositionalImageQuestion(
            question_number=q_num,
            correct_choice_1based=ans_1based,
            mark=mark_val,
            question_type=q_type,
            file_name=clean_fname,
            raw_bytes=raw_bytes,
            from_mcq_folder=in_mcq_dir,
            from_tf_folder=in_tf_dir,
        )

    low_name = clean_fname.lower()

    # 2. Root/Model Constants image
    if any(k in low_name for k in CONSTANTS_KEYWORDS):
        return ExternalAssetFile(role="constants", file_name=clean_fname, rel_path=rel_path, raw_bytes=raw_bytes)

    # 3. Direct Question Attachment (Q12.png / شكل 12.png / صورة 12.png)
    dm = DIRECT_Q_ATTACH_RE.match(clean_fname.translate(ARABIC_DIGITS_TRANS))
    if dm:
        return DirectAttachmentImage(
            target_question_number=int(dm.group(1)),
            file_name=clean_fname,
            raw_bytes=raw_bytes,
        )

    # 4. Standalone Essay / Memorization prompt
    if any(k in low_name for k in ESSAY_KEYWORDS):
        return ExternalAssetFile(role="essay_prompt", file_name=clean_fname, rel_path=rel_path, raw_bytes=raw_bytes)

    # 5. Reference Figure / Map
    if any(k in low_name for k in FIGURE_KEYWORDS):
        return ExternalAssetFile(role="map_figure", file_name=clean_fname, rel_path=rel_path, raw_bytes=raw_bytes)

    # 6. Unknown image -> return explicitly for structural inference or manual linking in preview UI
    return ExternalAssetFile(role="unmatched", file_name=clean_fname, rel_path=rel_path, raw_bytes=raw_bytes)


def _derive_model_root_for_image_dir(dir_part: str) -> Optional[str]:
    """
    Given a directory containing images (e.g. `قولبة تفاضل/21/MCQ`, `PAT 6/الصور/TFQ`,
    or root-level `MCQ` / `T&F` inside a single-model ZIP), strips known image container
    suffixes (`MCQ`, `T AND F`, `T&F`, `TFQ`, `الصور`) to find the owning model folder.
    Returns `""` when the owning model lives at the package root.
    """
    if not dir_part:
        return None
    parts = [p for p in dir_part.split("/") if p]
    stripped = list(parts)
    while stripped and _is_asset_sub_dir(stripped[-1]):
        stripped.pop()
    if len(stripped) < len(parts):
        return "/".join(stripped)
    return None


def group_entries_into_pat_bundles(
    entries: List[Tuple[str, bytes]],
) -> Tuple[List[PATModelBundle], List[ExternalAssetFile], List[str]]:
    """
    Groups uploaded `(relative_path, raw_bytes)` entries into ordered `PATModelBundle` objects.
    Supports BOTH Excel-anchored models AND Image-Only models (like Grade-12 Calculus & Algebra `2..30`).

    Returns `(ordered_bundles, shared_auxiliary_assets, error_messages)`.
    """
    clean_entries: List[Tuple[str, str, bytes]] = []
    for raw_path, raw_bytes in entries:
        if is_ignored_system_file(raw_path):
            continue
        norm_path = raw_path.replace("\\", "/").strip("/")
        dir_part = os.path.dirname(norm_path)
        fname = clean_path_segment(os.path.basename(norm_path))
        if not fname:
            continue
        clean_entries.append((dir_part, fname, raw_bytes))

    # 1. Discover ALL model anchor directories:
    #    (a) Every directory containing an Excel file
    #    (b) Every directory owning `MCQ/`, `T AND F/`, `T&F/`, `TFQ/`, or `الصور/` (even with NO Excel file!)
    excel_anchors: Dict[str, Tuple[str, bytes]] = {}
    image_only_anchors: set = set()

    for dir_part, fname, raw_bytes in clean_entries:
        low = fname.lower()
        if low.endswith(EXCEL_EXTENSIONS):
            if dir_part not in excel_anchors:
                excel_anchors[dir_part] = (fname, raw_bytes)
        elif low.endswith(IMAGE_EXTENSIONS):
            model_root = _derive_model_root_for_image_dir(dir_part)
            if model_root is not None:
                image_only_anchors.add(model_root)
            elif dir_part and not _is_asset_sub_dir(os.path.basename(dir_part)):
                # Also detect a numbered model folder containing Q#-#-# images directly
                if MINISTRY_IMG_QUESTION_RE.match(clean_path_segment(fname).translate(ARABIC_DIGITS_TRANS)):
                    image_only_anchors.add(dir_part)

    all_anchor_dirs = set(excel_anchors.keys()) | image_only_anchors

    # Exclude parent/container directories that sit strictly above 2+ child model folders
    # (e.g. a stray blank template `.xls` left at the subject root above `PT1..PT30`).
    container_parent_dirs = {
        d
        for d in all_anchor_dirs
        if sum(
            1
            for other in all_anchor_dirs
            if other != d and (d == "" or other.startswith(d + "/"))
        ) >= 2
    }
    if container_parent_dirs:
        all_anchor_dirs -= container_parent_dirs

    if not all_anchor_dirs:
        return [], [], [
            "لم يتم العثور على أي ملف Excel (.xls / .xlsx) أو مجلد أسئلة مصوّرة (MCQ / T&F / T AND F) داخل الحزمة المرفوعة."
        ]

    sorted_anchor_dirs = sorted(all_anchor_dirs, key=natural_pat_sort_key)
    anchor_dirs_by_depth = sorted(all_anchor_dirs, key=lambda d: len(d), reverse=True)

    bundles_by_dir: Dict[str, PATModelBundle] = {}
    for idx, d in enumerate(sorted_anchor_dirs, start=1):
        xls_pair = excel_anchors.get(d)
        fname = xls_pair[0] if xls_pair else None
        fbytes = xls_pair[1] if xls_pair else None
        folder_name = clean_path_segment(os.path.basename(d)) if d else (os.path.splitext(fname)[0] if fname else f"PAT {idx}")
        pat_num = extract_pat_number(
            folder_name,
            extract_pat_number(os.path.splitext(fname)[0], idx) if fname else idx,
        )
        pat_label = folder_name or f"PAT {pat_num}"
        bundles_by_dir[d] = PATModelBundle(
            folder_key=d or (fname or f"model_{idx}"),
            pat_label=pat_label,
            pat_number=pat_num,
            excel_file_name=fname,
            excel_bytes=fbytes,
        )

    shared_auxiliary_assets: List[ExternalAssetFile] = []

    # 2. Attach every external image to its nearest owning model directory (or shared root auxiliary)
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
            # Image lives at package root above all PAT folders (e.g. Physics `الثوابت سطرين.png`)
            asset = _classify_external_image(f"{dir_part}/{fname}" if dir_part else fname, fname, raw_bytes)
            if isinstance(asset, ExternalAssetFile):
                shared_auxiliary_assets.append(asset)
            else:
                shared_auxiliary_assets.append(
                    ExternalAssetFile(role="constants", file_name=fname, rel_path=f"{dir_part}/{fname}", raw_bytes=raw_bytes)
                )
            continue

        bundle = bundles_by_dir[owner_dir]
        bundle.all_images_by_name[clean_path_segment(fname).lower()] = (clean_path_segment(fname), raw_bytes)
        rel_inside = os.path.relpath(f"{dir_part}/{fname}" if dir_part else fname, owner_dir or ".")
        asset = _classify_external_image(rel_inside, fname, raw_bytes)
        if isinstance(asset, PositionalImageQuestion):
            bundle.positional_images.append(asset)
        elif isinstance(asset, DirectAttachmentImage):
            bundle.direct_attachments.append(asset)
        elif asset.role == "constants":
            shared_auxiliary_assets.append(asset)
        elif asset.role == "essay_prompt":
            bundle.essay_prompts.append(asset)
        elif asset.role == "map_figure":
            bundle.reference_figures.append(asset)
        else:
            bundle.unmatched_assets.append(asset)

    ordered_bundles = sorted(
        bundles_by_dir.values(),
        key=lambda b: (b.pat_number, natural_pat_sort_key(b.pat_label)),
    )
    for b in ordered_bundles:
        b.positional_images.sort(key=lambda p: (0 if p.question_type == "True/False" else 1, p.question_number))
        b.direct_attachments.sort(key=lambda a: a.target_question_number)
        b.reference_figures.sort(key=lambda a: natural_pat_sort_key(a.file_name))
        b.essay_prompts.sort(key=lambda a: natural_pat_sort_key(a.file_name))
        b.unmatched_assets.sort(key=lambda a: natural_pat_sort_key(a.file_name))

    return ordered_bundles, shared_auxiliary_assets, []


def _default_section_header(q_type: str, sample_mark: float) -> str:
    """Clean standard Ministry section instruction when an Image-Only model has no Excel file."""
    if q_type == "True/False":
        return "ظلل في ورقة الإجابة الدائرة التي تحتوي على الحرف (ص) للإجابة الصحيحة والحرف (خ) للإجابة الخطأ بحسب رقم الفقرة لكل مما يأتي: درجة لكل فقرة."
    mark_label = "ثلاث درجات لكل فقرة" if abs(sample_mark - 3.0) < 0.01 else ("درجتان لكل فقرة" if abs(sample_mark - 2.0) < 0.01 else f"{sample_mark} درجة لكل فقرة")
    return f"اختر الإجابة الصحيحة ثم ظلل في ورقة الإجابة الدائرة بحسب الاختيار ورقم الفقرة لكل مما يأتي: {mark_label}."


def merge_external_assets_into_questions(
    excel_questions: List[dict],
    bundle: PATModelBundle,
) -> Tuple[List[dict], List[dict], Dict[str, int]]:
    """
    Merges ALL external assets cleanly into parsed Excel questions (or builds Image-Only questions)
    while guaranteeing 100% Zero-Mix order and Zero Silent Drops.

    Returns `(merged_questions, unmatched_images_payload, stats_dict)`.
    """
    stats = {
        "positional_tfq_merged": 0,
        "positional_mcq_merged": 0,
        "direct_attachments_linked": 0,
        "excel_col_images_linked": 0,
        "reference_figures_linked": 0,
        "essay_prompts_added": 0,
        "unmatched_images_count": 0,
    }
    consumed_image_names: set = set()

    # --- Step 0: Resolve any explicit filename written inside Excel's `صورة السؤال` column ---
    for q in excel_questions:
        ref_name = clean_path_segment(q.get("question_image_ref") or "")
        if ref_name and not q.get("image"):
            hit = bundle.all_images_by_name.get(ref_name.lower())
            if not hit:
                # Also try matching without extension
                stem = os.path.splitext(ref_name)[0].lower()
                for k, v in bundle.all_images_by_name.items():
                    if os.path.splitext(k)[0] == stem:
                        hit = v
                        break
            if hit:
                fname_hit, raw_b = hit
                q["image"] = save_staged_image(raw_b, os.path.splitext(fname_hit)[1].lstrip(".") or "png")
                q["source_image_name"] = fname_hit
                consumed_image_names.add(fname_hit.lower())
                stats["excel_col_images_linked"] += 1

    # Filter out any images already consumed by explicit Excel column references
    pos_images = [p for p in bundle.positional_images if p.file_name.lower() not in consumed_image_names]
    direct_atts = [d for d in bundle.direct_attachments if d.file_name.lower() not in consumed_image_names]
    ref_figs = [f for f in bundle.reference_figures if f.file_name.lower() not in consumed_image_names]
    essay_imgs = [e for e in bundle.essay_prompts if e.file_name.lower() not in consumed_image_names]
    unmatched_raw = [u for u in bundle.unmatched_assets if u.file_name.lower() not in consumed_image_names]

    # --- Step 1: Positional Slot-Aware Merge (Science, Biology, Chemistry, Physics, Calculus, Algebra) ---
    if pos_images:
        tf_excel = [q for q in excel_questions if q.get("question_type") == "True/False"]
        mcq_excel = [q for q in excel_questions if q.get("question_type") != "True/False"]

        tf_img_list = [p for p in pos_images if p.question_type == "True/False"]
        mcq_img_list = [p for p in pos_images if p.question_type != "True/False"]

        total_tf_slots = len(tf_excel) + len(tf_img_list)
        total_mcq_slots = len(mcq_excel) + len(mcq_img_list)
        total_slots = total_tf_slots + total_mcq_slots

        # Smart Chemistry Local-Numbering Detector:
        # In Chemistry, MCQ folder images are numbered Q1..Q30 (local within MCQ section) instead of Q21..Q50!
        # Detect cleanly: if total_tf_slots > 0 and ANY MCQ-folder image has question_number <= total_tf_slots
        # AND max(mcq question_numbers) <= total_mcq_slots, shift all MCQ image numbers by +total_tf_slots!
        mcq_local_offset = 0
        if total_tf_slots > 0 and mcq_img_list:
            mcq_nums = [p.question_number for p in mcq_img_list]
            if min(mcq_nums) <= total_tf_slots and max(mcq_nums) <= total_mcq_slots:
                mcq_local_offset = total_tf_slots

        tf_imgs: Dict[int, PositionalImageQuestion] = {}
        duplicate_slot_errors: List[dict] = []
        for p in tf_img_list:
            if p.question_number in tf_imgs:
                duplicate_slot_errors.append({
                    "code": "ERR_DUPLICATE_QUESTION_NUMBER",
                    "row": 0,
                    "message": f"تكرار رقم صورة الصح والخطأ Q{p.question_number} ({p.file_name}).",
                })
            tf_imgs[p.question_number] = p

        mcq_imgs: Dict[int, PositionalImageQuestion] = {}
        for p in mcq_img_list:
            global_slot = p.question_number + mcq_local_offset
            if global_slot in mcq_imgs:
                duplicate_slot_errors.append({
                    "code": "ERR_DUPLICATE_QUESTION_NUMBER",
                    "row": 0,
                    "message": f"تكرار رقم صورة الاختيار Q{p.question_number} ({p.file_name}).",
                })
            mcq_imgs[global_slot] = p

        tf_section = next((q.get("section_header") for q in tf_excel if q.get("section_header")), "") or _default_section_header(
            "True/False", tf_img_list[0].mark if tf_img_list else 1.0
        )
        mcq_section = next((q.get("section_header") for q in mcq_excel if q.get("section_header")), "") or _default_section_header(
            "Single Choice", mcq_img_list[0].mark if mcq_img_list else 2.0
        )

        def _build_image_question_dict(p: PositionalImageQuestion, slot_idx: int, section_hdr: str) -> dict:
            staged_url = save_staged_image(p.raw_bytes, os.path.splitext(p.file_name)[1].lstrip(".") or "png")
            correct_0based = max(0, p.correct_choice_1based - 1)
            q_errs = []
            if p.question_type == "True/False":
                if p.correct_choice_1based not in (1, 2):
                    q_errs.append({
                        "code": "ERR_INVALID_ANSWER",
                        "row": 0,
                        "message": f"سؤال مصوّر {p.file_name}: إجابة الصح والخطأ ({p.correct_choice_1based}) يجب أن تكون 1 أو 2.",
                    })
                opts = [
                    {"order_index": 0, "text": "صح", "image": None, "is_true": correct_0based == 0},
                    {"order_index": 1, "text": "خطأ", "image": None, "is_true": correct_0based == 1},
                ]
                stats["positional_tfq_merged"] += 1
            else:
                if p.correct_choice_1based < 1 or p.correct_choice_1based > 4:
                    q_errs.append({
                        "code": "ERR_INVALID_ANSWER",
                        "row": 0,
                        "message": f"سؤال مصوّر {p.file_name}: رقم الإجابة الصحيحة ({p.correct_choice_1based}) خارج النطاق 1–4.",
                    })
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
                "content": "",
                "image": staged_url,
                "options": opts,
                "correct_option_index": correct_0based if not q_errs else None,
                "correct_answer_raw": str(p.correct_choice_1based),
                "answer_text": "",
                "mark": round(p.mark, 2),
                "source_image_name": p.file_name,
                "errors": q_errs,
                "warnings": [],
            }

        merged: List[dict] = []
        tf_iter = iter(tf_excel)
        mcq_iter = iter(mcq_excel)
        used_tf_slots = set()
        used_mcq_slots = set()

        for slot in range(1, total_tf_slots + 1):
            if slot in tf_imgs:
                used_tf_slots.add(slot)
                merged.append(_build_image_question_dict(tf_imgs[slot], slot, tf_section))
            else:
                q_item = next(tf_iter, None)
                if q_item is not None:
                    q_item["order_index"] = slot
                    merged.append(q_item)
        for leftover in tf_iter:
            merged.append(leftover)
        # Include any TF image whose number was outside 1..total_tf_slots (keeps gap audible to validator!)
        for qn in sorted(k for k in tf_imgs.keys() if k not in used_tf_slots):
            merged.append(_build_image_question_dict(tf_imgs[qn], qn, tf_section))

        for slot in range(total_tf_slots + 1, total_slots + 1):
            if slot in mcq_imgs:
                used_mcq_slots.add(slot)
                merged.append(_build_image_question_dict(mcq_imgs[slot], slot, mcq_section))
            else:
                q_item = next(mcq_iter, None)
                if q_item is not None:
                    q_item["order_index"] = slot
                    merged.append(q_item)
        for leftover in mcq_iter:
            merged.append(leftover)
        for qn in sorted(k for k in mcq_imgs.keys() if k not in used_mcq_slots):
            merged.append(_build_image_question_dict(mcq_imgs[qn], qn, mcq_section))

        if duplicate_slot_errors and merged:
            merged[0].setdefault("errors", []).extend(duplicate_slot_errors)

        questions = merged
    else:
        questions = list(excel_questions)

    # --- Step 2: Direct Question Attachments by number (`Q12.png`, `شكل 12.png`, `صورة 12.png`) ---
    for att in direct_atts:
        idx_0 = att.target_question_number - 1
        staged_url = save_staged_image(att.raw_bytes, os.path.splitext(att.file_name)[1].lstrip(".") or "png")
        if 0 <= idx_0 < len(questions) and not questions[idx_0].get("image"):
            questions[idx_0]["image"] = staged_url
            questions[idx_0]["source_image_name"] = att.file_name
            stats["direct_attachments_linked"] += 1
        else:
            unmatched_raw.append(
                ExternalAssetFile(role="unmatched", file_name=att.file_name, rel_path=att.file_name, raw_bytes=att.raw_bytes)
            )

    # --- Step 3: Smart Structural Inference for Unrecognized Image Filenames ---
    # Even if a supervisor renamed `الحفظ 22.PNG` to `img1.png`, infer cleanly when unambiguous!
    remaining_unmatched: List[ExternalAssetFile] = []
    if unmatched_raw:
        current_marks = sum(float(q.get("mark") or 0) for q in questions)
        map_q_indices = [
            i for i, q in enumerate(questions)
            if not q.get("image") and any(k in (q.get("content") or "") for k in ("خريط", "الشكل", "الرسم", "الصورة المقابلة"))
        ]
        if len(unmatched_raw) == 1 and not essay_imgs and (70.0 <= current_marks <= 79.5) and not map_q_indices:
            # Structural match: missing 0.5..10 marks from 80 and no map question -> treat as essay prompt with warning
            u = unmatched_raw[0]
            essay_imgs.append(u)
        elif len(unmatched_raw) == 1 and not ref_figs and map_q_indices:
            ref_figs.append(unmatched_raw[0])
        else:
            remaining_unmatched = list(unmatched_raw)

    # --- Step 4: Link Reference Figures / Shared Maps (e.g. Social Studies Map for Q49-50) ---
    for fig in ref_figs:
        staged_url = save_staged_image(fig.raw_bytes, os.path.splitext(fig.file_name)[1].lstrip(".") or "png")
        matching_indices = [
            i for i, q in enumerate(questions)
            if not q.get("image") and any(k in (q.get("content") or "") for k in ("خريط", "الشكل", "الرسم", "الصورة المقابلة", "الجدول المقابل"))
        ]
        if matching_indices:
            first_i = matching_indices[0]
            questions[first_i]["image"] = staged_url
            questions[first_i]["source_image_name"] = fig.file_name
            if len(matching_indices) >= 2:
                first_num = first_i + 1
                last_num = matching_indices[-1] + 1
                is_map = "خريط" in (questions[first_i].get("content") or "") or "خريط" in fig.file_name
                noun = "الخريطة التالية" if is_map else "الشكل التالي"
                shared_hdr = f"تأمل {noun} ثم أجب عن السؤالين ({first_num} – {last_num}):" if len(matching_indices) == 2 else f"تأمل {noun} ثم أجب عن الأسئلة ({first_num} – {last_num}):"
                questions[first_i]["section_header"] = shared_hdr
            stats["reference_figures_linked"] += 1
        else:
            # Never guess blindly on an unrelated question; expose in unmatched_images for manual one-click link!
            remaining_unmatched.append(fig)

    # --- Step 5: Append Standalone Essay / Memorization Prompts (e.g. Quran الحفظ) ---
    if essay_imgs:
        current_marks = sum(float(q.get("mark") or 0) for q in questions)
        gap_to_80 = round(80.0 - current_marks, 2)
        per_essay_mark = (
            round(gap_to_80 / len(essay_imgs), 2)
            if (0.5 <= gap_to_80 <= 20.0)
            else 4.0
        )

        for ep in essay_imgs:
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
                "answer_text": "سؤال مقالي يُصحح يدوياً خلف ورقة الأسئلة.",
                "mark": per_essay_mark,
                "source_image_name": ep.file_name,
                "errors": [],
                "warnings": (
                    [{
                        "code": "WARN_INFERRED_ESSAY_IMAGE",
                        "row": 0,
                        "message": f"تم إلحاق الصورة «{ep.file_name}» كسؤال مقالي مكمّل للدرجة الكلية؛ يرجى المراجعة قبل الحفظ.",
                    }]
                    if ep.role == "unmatched"
                    else []
                ),
            })
            stats["essay_prompts_added"] += 1

    # --- Step 6: Stage Unmatched Images for Manual One-Click Linking in Preview Dialog ---
    unmatched_payload: List[dict] = []
    for u in remaining_unmatched:
        staged_url = save_staged_image(u.raw_bytes, os.path.splitext(u.file_name)[1].lstrip(".") or "png")
        unmatched_payload.append({
            "file_name": u.file_name,
            "image": staged_url,
        })
    stats["unmatched_images_count"] = len(unmatched_payload)

    # Normalize final 1..N order_index and deduplicate consecutive identical section_header strings
    prev_sec = ""
    for idx, q in enumerate(questions, start=1):
        q["order_index"] = idx
        sec = (q.get("section_header") or "").strip()
        if sec and sec == prev_sec:
            q["section_header"] = ""
        elif sec:
            prev_sec = sec

    return questions, unmatched_payload, stats
