"""
Unified Excel Reader Service (.xls + .xlsx/.xlsm).

Provides a clean, format-agnostic `UnifiedWorkbook` / `UnifiedSheet` abstraction so
downstream parsers never need to branch on legacy BIFF8 (`.xls` via `xlrd`) versus
OOXML (`.xlsx`/`.xlsm` via `openpyxl`).
"""

from __future__ import annotations

import io
import os
import re
import time
import uuid
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple


@dataclass
class UnifiedSheet:
    """Format-agnostic representation of a single Excel worksheet."""

    name: str
    index_1based: int
    rows: List[List[Any]]
    images_by_cell: Dict[Tuple[int, int], str] = field(default_factory=dict)

    @property
    def max_row(self) -> int:
        return len(self.rows)

    @property
    def max_col(self) -> int:
        return max((len(r) for r in self.rows), default=0)

    def cell_value(self, row_1based: int, col_1based: int) -> Any:
        r = row_1based - 1
        c = col_1based - 1
        if r < 0 or r >= len(self.rows):
            return None
        row = self.rows[r]
        if c < 0 or c >= len(row):
            return None
        return row[c]


@dataclass
class UnifiedWorkbook:
    """Format-agnostic workbook returned by `read_excel_workbook`."""

    file_name: str
    file_format: str  # "xlsx" | "xls"
    sheets: List[UnifiedSheet]

    @property
    def sheet_names(self) -> List[str]:
        return [s.name for s in self.sheets]

    def get_sheet(self, name: str) -> Optional[UnifiedSheet]:
        for s in self.sheets:
            if s.name == name:
                return s
        return None


def guess_image_mime_and_ext(raw_bytes: bytes, fallback_ext: str = "png") -> Tuple[str, str]:
    """Detects image MIME type and safe file extension from magic bytes."""
    if raw_bytes.startswith(b"\x89PNG"):
        return "image/png", "png"
    if raw_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", "jpg"
    if raw_bytes.startswith(b"GIF8"):
        return "image/gif", "gif"
    if raw_bytes.startswith(b"RIFF") and b"WEBP" in raw_bytes[:16]:
        return "image/webp", "webp"
    if raw_bytes.startswith(b"BM"):
        return "image/bmp", "bmp"
    ext = (fallback_ext or "png").lower().lstrip(".")
    if ext == "jpeg":
        ext = "jpg"
    if ext not in ("png", "jpg", "gif", "webp", "bmp"):
        ext = "png"
    mime = f"image/{'jpeg' if ext == 'jpg' else ext}"
    return mime, ext


_LAST_STAGED_PRUNE_TS: float = 0.0
_STAGED_PRUNE_INTERVAL_SECONDS: float = 600.0
_STAGED_FILE_RE = re.compile(r"^[a-f0-9]{32}\.(png|jpg|jpeg|gif|webp)$")


def prune_stale_staged_images(max_age_seconds: int = 86400) -> int:
    """
    Removes abandoned staged preview images older than `max_age_seconds` (default 24h)
    from `MEDIA_ROOT/staged_ready_models/`. Returns the number of deleted files.
    """
    from django.conf import settings as django_settings

    staged_dir = os.path.join(django_settings.MEDIA_ROOT, "staged_ready_models")
    if not os.path.isdir(staged_dir):
        return 0
    removed = 0
    cutoff = time.time() - max_age_seconds
    try:
        with os.scandir(staged_dir) as it:
            for entry in it:
                try:
                    if entry.is_file() and entry.stat().st_mtime < cutoff:
                        os.remove(entry.path)
                        removed += 1
                except OSError:
                    pass
    except OSError:
        pass
    return removed


def cleanup_staged_images_from_models(models_list: list) -> int:
    """
    Safely deletes staged preview files referenced by committed models (and any
    unmatched preview images bundled with them) right after DB transaction commit.
    """
    from django.conf import settings as django_settings

    if not models_list:
        return 0
    staged_dir = os.path.join(django_settings.MEDIA_ROOT, "staged_ready_models")
    if not os.path.isdir(staged_dir):
        return 0

    refs = set()
    for m in models_list:
        if not isinstance(m, dict):
            continue
        for q in (m.get("questions") or []):
            if not isinstance(q, dict):
                continue
            if q.get("image"):
                refs.add(q["image"])
            for o in (q.get("options") or []):
                if isinstance(o, dict) and o.get("image"):
                    refs.add(o["image"])
        for u in (m.get("unmatched_images") or []):
            if isinstance(u, dict) and u.get("image"):
                refs.add(u["image"])

    removed = 0
    for ref in refs:
        if not isinstance(ref, str) or "staged_ready_models/" not in ref:
            continue
        clean_name = os.path.basename(ref.split("?", 1)[0])
        if not _STAGED_FILE_RE.match(clean_name):
            continue
        fpath = os.path.join(staged_dir, clean_name)
        try:
            if os.path.isfile(fpath):
                os.remove(fpath)
                removed += 1
        except OSError:
            pass
    return removed


def save_staged_image(raw_bytes: bytes, fallback_ext: str = "png") -> str:
    """
    Persists extracted or external model images into `MEDIA_ROOT/staged_ready_models/<uuid32>.<ext>`
    and returns a clean `/media/staged_ready_models/<uuid32>.<ext>` URL.
    """
    global _LAST_STAGED_PRUNE_TS
    from django.conf import settings as django_settings

    _, safe_ext = guess_image_mime_and_ext(raw_bytes, fallback_ext)
    if safe_ext == "bmp":
        # Convert BMP to PNG for universal browser & PDF rendering
        try:
            from PIL import Image as PILImage
            buf = io.BytesIO()
            PILImage.open(io.BytesIO(raw_bytes)).convert("RGB").save(buf, format="PNG")
            raw_bytes = buf.getvalue()
            safe_ext = "png"
        except Exception:
            safe_ext = "png"

    staged_dir = os.path.join(django_settings.MEDIA_ROOT, "staged_ready_models")
    os.makedirs(staged_dir, exist_ok=True)

    # Throttled cleanup of stale staged files (>24h old): runs at most once per 10 minutes
    # instead of O(N^2) os.listdir on every single image during 1,200-image uploads!
    now_ts = time.time()
    if (now_ts - _LAST_STAGED_PRUNE_TS) >= _STAGED_PRUNE_INTERVAL_SECONDS:
        _LAST_STAGED_PRUNE_TS = now_ts
        prune_stale_staged_images(86400)

    filename = f"{uuid.uuid4().hex}.{safe_ext}"
    full_path = os.path.join(staged_dir, filename)
    with open(full_path, "wb") as fp:
        fp.write(raw_bytes)
    return f"/media/staged_ready_models/{filename}"


def _extract_xlsx_embedded_images(ws, raw_xlsx_bytes: bytes, sheet_index_1based: int) -> Dict[Tuple[int, int], str]:
    """
    Extracts embedded images from an openpyxl worksheet and stages them to disk.
    Supports standard floating/anchored images (`ws._images`) and Excel 365 Place-in-Cell (`xl/richData/`).
    """
    import openpyxl

    images_by_cell: Dict[Tuple[int, int], str] = {}

    # 1. Standard openpyxl anchored images
    for img in getattr(ws, "_images", []):
        try:
            anchor = getattr(img, "anchor", None)
            from_marker = getattr(anchor, "_from", None)
            if from_marker is None:
                continue
            r = int(from_marker.row) + 1
            c = int(from_marker.col) + 1
            raw_bytes = img._data() if callable(getattr(img, "_data", None)) else getattr(img, "_data", None)
            if not raw_bytes:
                continue
            fmt = getattr(img, "format", "png") or "png"
            images_by_cell[(r, c)] = save_staged_image(raw_bytes, fmt)
        except Exception:
            continue

    # 2. Excel 365+ "Place in Cell" images via OOXML richData inspection
    if raw_xlsx_bytes:
        try:
            with zipfile.ZipFile(io.BytesIO(raw_xlsx_bytes)) as zf:
                names = set(zf.namelist())
                if "xl/metadata.xml" in names and "xl/richData/rdrichvaluestructure.xml" in names:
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
                                                col_idx = openpyxl.utils.column_index_from_string(m.group(1))
                                                row_idx = int(m.group(2))
                                                if (row_idx, col_idx) not in images_by_cell:
                                                    raw_img = zf.read(m_path)
                                                    ext = os.path.splitext(m_path)[1].lstrip(".") or "png"
                                                    images_by_cell[(row_idx, col_idx)] = save_staged_image(raw_img, ext)
        except Exception:
            pass

    return images_by_cell


def _is_ole2_xls(raw_bytes: bytes, file_name: str) -> bool:
    """Detects legacy BIFF8 `.xls` files reliably via OLE2 magic header or extension."""
    if raw_bytes.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return True
    return file_name.lower().endswith(".xls") and not raw_bytes.startswith(b"PK\x03\x04")


def read_excel_workbook(file_name: str, raw_bytes: bytes, extract_images: bool = True) -> UnifiedWorkbook:
    """
    Reads either a legacy `.xls` (BIFF8 via `xlrd`) or modern `.xlsx`/`.xlsm` (OOXML via `openpyxl`)
    into a `UnifiedWorkbook`.
    """
    if _is_ole2_xls(raw_bytes, file_name):
        import xlrd

        wb = xlrd.open_workbook(file_contents=raw_bytes)
        sheets: List[UnifiedSheet] = []
        for s_idx, s_name in enumerate(wb.sheet_names(), start=1):
            sh = wb.sheet_by_name(s_name)
            rows: List[List[Any]] = []
            for r in range(sh.nrows):
                row_vals: List[Any] = []
                for c in range(sh.ncols):
                    cell = sh.cell(r, c)
                    val = cell.value
                    # xlrd returns numbers like 1.0 for integer cells; keep clean int if exact
                    if cell.ctype == xlrd.XL_CELL_NUMBER and isinstance(val, float) and val.is_integer():
                        val = int(val)
                    row_vals.append(val)
                rows.append(row_vals)
            sheets.append(UnifiedSheet(name=s_name, index_1based=s_idx, rows=rows, images_by_cell={}))
        return UnifiedWorkbook(file_name=file_name, file_format="xls", sheets=sheets)

    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), data_only=True)
    sheets = []
    for s_idx, s_name in enumerate(wb.sheetnames, start=1):
        ws = wb[s_name]
        max_r = ws.max_row or 0
        max_c = ws.max_column or 0
        rows = [
            [ws.cell(row=r, column=c).value for c in range(1, max_c + 1)]
            for r in range(1, max_r + 1)
        ]
        images_map = _extract_xlsx_embedded_images(ws, raw_bytes, s_idx) if extract_images else {}
        sheets.append(UnifiedSheet(name=s_name, index_1based=s_idx, rows=rows, images_by_cell=images_map))
    return UnifiedWorkbook(file_name=file_name, file_format="xlsx", sheets=sheets)
