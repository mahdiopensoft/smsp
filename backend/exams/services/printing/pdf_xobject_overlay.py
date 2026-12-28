"""
High-Speed Variable Data Printing (VDP) — PDF Form XObject Overlay Engine.
Renders unique Master Models ONCE in parallel as shared deduplicated PDF Form XObjects
and composites 1,000+ student overlays over them with zero asset duplication.
"""
from __future__ import annotations

import hashlib
import html
import io
import json
import math
import re
from typing import Any, Mapping, Optional, Sequence

import pypdf

from exams.services.printing.pdf_xobject_composer import (
    PARSED_MASTER_LOCK,
    get_parsed_master_reader,
    page_to_shared_form_xobject,
    place_form_xobject_under_page,
)
from exams.services.printing.vector_codes_svg import build_code128_inline_svg, build_qr_inline_svg
from exams.services.vector_pdf_browser_pool import (
    get_worker_pool_size,
    render_html_chunks_separate,
    render_html_chunks_to_pdf_bytes,
)

_FONT_FACE_RE = re.compile(r"@font-face\s*\{[^}]*\}", re.IGNORECASE | re.DOTALL)
_SCRIPT_STRIP_RE = re.compile(r"<script\b[^>]*>.*?</script>", re.IGNORECASE | re.DOTALL)


def extract_font_faces_css(css_text: str) -> str:
    """Extract all `@font-face` blocks from rewritten CSS so overlay pages use exact local fonts."""
    return "\n".join(_FONT_FACE_RE.findall(css_text)) if css_text else ""


def _build_overlay_css(width_mm: float, height_mm: float, font_face_css: str) -> str:
    safe_h = max(10.0, height_mm - 0.2)
    return (
        f"{font_face_css}\n"
        f"@page {{ size: {width_mm}mm {height_mm}mm; margin: 0 !important; }}\n"
        "*, *::before, *::after { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }\n"
        "html, body { margin: 0; padding: 0; background: transparent !important; "
        "font-family: 'MinistryArabic', 'Traditional Arabic', 'Cairo', 'Arial', sans-serif; }\n"
        f".vdp-page {{ position: relative; width: {width_mm}mm; height: {safe_h:.2f}mm; "
        "overflow: hidden; page-break-after: always; break-after: page; background: transparent !important; }\n"
        ".vdp-page:last-child { page-break-after: auto; break-after: auto; }\n"
        ".vdp-slot { position: absolute; display: flex; align-items: center; justify-content: center; "
        "text-align: center; color: #000; line-height: 1.1; overflow: hidden; white-space: nowrap; }\n"
        ".vdp-slot.is-bold { font-weight: 800; }\n"
        ".vdp-slot.is-mono { font-family: 'Arial', 'Courier New', monospace; font-weight: 800; }\n"
        ".vdp-wm { position: absolute; transform: translate(-50%, -50%) rotate(-30deg); "
        "font-weight: 900; color: rgba(15, 23, 42, 0.085); pointer-events: none; white-space: nowrap; }\n"
        ".vdp-slot svg, .vdp-slot img { width: 100%; height: 100%; display: block; object-fit: contain; }\n"
        ".vdp-slot img.is-cover { object-fit: cover; }\n"
    )


def _render_slot_div(box: Mapping[str, Any], inner_html: str, extra_cls: str = "") -> str:
    if not inner_html:
        return ""
    left, top = float(box.get("left_pct", 0)), float(box.get("top_pct", 0))
    width, height = float(box.get("width_pct", 0)), float(box.get("height_pct", 0))
    if width <= 0 or height <= 0:
        return ""
    font_px = float(box.get("font_px", 12))
    align = str(box.get("align", "center"))
    justify = "flex-end" if align == "right" else ("flex-start" if align == "left" else "center")
    cls = f"vdp-slot {extra_cls}".strip()
    return (
        f'<div class="{cls}" dir="rtl" style="left:{left:.4f}%;top:{top:.4f}%;'
        f'width:{width:.4f}%;height:{height:.4f}%;font-size:{font_px:.2f}px;justify-content:{justify};">'
        f"{inner_html}</div>"
    )


def _build_student_overlay_pages_html(
    student: Mapping[str, Any], version_boxes: Mapping[str, Any], page_count: int
) -> str:
    """Build `page_count` lightweight transparent `<div class="vdp-page">` blocks for one student."""
    slots = version_boxes.get("slots") or {}
    watermarks_by_page = version_boxes.get("watermarks") or []

    name = html.escape(str(student.get("student_name") or ""))
    seat = html.escape(str(student.get("seat_number") or ""))
    secret = html.escape(str(student.get("secret_number") or ""))
    env_no = html.escape(str(student.get("envelope_no") or ""))
    center_name = html.escape(str(student.get("center_name") or ""))
    center_code = html.escape(str(student.get("center_code") or ""))
    gov_name = html.escape(str(student.get("governorate_name") or ""))
    dir_name = html.escape(str(student.get("directorate_name") or ""))
    wm_text = html.escape(str(student.get("watermark") or seat or ""))
    photo_uri = str(student.get("student_photo_uri") or "")

    qr_payload = str(student.get("qr_value") or "").strip()
    bc_payload = str(student.get("barcode_value") or "").strip()
    qr_svg = build_qr_inline_svg(qr_payload) if qr_payload else str(student.get("qr_inline_svg") or "")
    if not qr_svg and student.get("qr_data_url"):
        qr_svg = f'<img src="{html.escape(str(student["qr_data_url"]), quote=True)}" alt="QR" />'

    pages_out: list[str] = []
    for p_idx in range(max(1, page_count)):
        items: list[str] = []
        if p_idx == 0:
            for key, val, cls in (
                ("student_name", name, "is-bold"),
                ("seat_number", seat, "is-mono"),
                ("secret_number", secret, "is-mono"),
                ("envelope_no", env_no, "is-mono"),
                ("center_name", center_name, "is-bold"),
                ("center_code", center_code, "is-mono"),
                ("governorate", gov_name, ""),
                ("directorate", dir_name, ""),
            ):
                if key in slots and val:
                    items.append(_render_slot_div(slots[key], val, cls))
            if "qr_code" in slots and qr_svg:
                items.append(_render_slot_div(slots["qr_code"], qr_svg))
            if "top_left_barcode" in slots and qr_payload:
                items.append(_render_slot_div(slots["top_left_barcode"], build_code128_inline_svg(qr_payload)))
            if "top_right_barcode" in slots and bc_payload:
                items.append(_render_slot_div(slots["top_right_barcode"], build_code128_inline_svg(bc_payload)))
            if "student_photo" in slots and photo_uri:
                safe_p = html.escape(photo_uri, quote=True)
                items.append(_render_slot_div(slots["student_photo"], f'<img src="{safe_p}" class="is-cover" />'))

        if wm_text and p_idx < len(watermarks_by_page):
            for wm in watermarks_by_page[p_idx] or []:
                lx, ty, fpx = float(wm.get("left_pct", 50)), float(wm.get("top_pct", 50)), float(wm.get("font_px", 26))
                items.append(
                    f'<div class="vdp-wm" style="left:{lx:.2f}%;top:{ty:.2f}%;font-size:{fpx:.1f}px;">{wm_text}</div>'
                )
        pages_out.append(f'<div class="vdp-page">{"".join(items)}</div>')
    return "".join(pages_out)


def _split_balanced(items: Sequence[Any], n_chunks: int) -> list[list[Any]]:
    total = len(items)
    if total == 0:
        return []
    k = max(1, min(n_chunks, total))
    base, rem = divmod(total, k)
    out, pos = [], 0
    for i in range(k):
        sz = base + (1 if i < rem else 0)
        out.append(list(items[pos : pos + sz]))
        pos += sz
    return out


def render_vdp_xobject_packet_pdf(
    *,
    rewritten_base_templates: Mapping[str, str],
    slot_boxes: Mapping[str, Mapping[str, Any]],
    roster: Sequence[Mapping[str, Any]],
    rewritten_css: str,
    font_face_css: str,
    width_mm: float,
    height_mm: float,
    title: str = "VDP_Packet",
    report_start_pdf: Optional[bytes] = None,
    report_end_pdf: Optional[bytes] = None,
    master_cache_reader=None,
    master_cache_writer=None,
) -> bytes:
    """
    True PDF Form XObject Variable Data Printing:
      - Renders ONLY versions actually referenced in `roster`, deduplicated by SHA-256 HTML hash.
      - Renders all uncached Master Base PDFs IN PARALLEL across all warm Chromium workers.
      - Deduplicates identical fonts/images/SVG streams across models via `fast_clone_dedup`.
    """
    needed_vids = {str(st.get("version_id") or "") for st in roster if st.get("version_id") is not None}
    size_rule = (
        f"@page {{ size: {width_mm}mm {height_mm}mm; margin: 0 !important; }}\n"
        "html, body { margin: 0 !important; padding: 0 !important; }"
    )

    vid_to_hash: dict[str, str] = {}
    hash_to_pdf: dict[str, bytes] = {}
    to_render_hashes: list[str] = []
    to_render_docs: list[str] = []

    for vid in sorted(needed_vids):
        tpl_html = rewritten_base_templates.get(vid)
        if not tpl_html or not tpl_html.strip():
            raise ValueError(f"قالب النموذج الأساسي ({vid}) غير متوفر أو فارغ للدمج.")
        tpl_hash = hashlib.sha256(
            f"vdp_master_v1|{width_mm}|{height_mm}|{rewritten_css}|{tpl_html}".encode("utf-8")
        ).hexdigest()
        vid_to_hash[vid] = tpl_hash
        if tpl_hash in hash_to_pdf or tpl_hash in to_render_hashes:
            continue
        cached_master = master_cache_reader(f"master_{tpl_hash}") if master_cache_reader else None
        if cached_master:
            hash_to_pdf[tpl_hash] = cached_master
        else:
            to_render_hashes.append(tpl_hash)
            to_render_docs.append(
                "<!DOCTYPE html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\"/>"
                f"<title>{title}_M{vid}</title><style>{rewritten_css}\n{size_rule}</style></head>"
                f"<body><div id=\"print-root\"><div class=\"packet-print-inner\">{tpl_html}</div></div></body></html>"
            )

    if to_render_docs:
        rendered_masters = render_html_chunks_separate(to_render_docs)
        for tpl_hash, pdf_b in zip(to_render_hashes, rendered_masters):
            hash_to_pdf[tpl_hash] = pdf_b
            if master_cache_writer:
                master_cache_writer(f"master_{tpl_hash}", pdf_b)

    writer = pypdf.PdfWriter()
    seen_refs: dict = {}
    seen_streams: dict = {}
    hash_xobjects: dict[str, list[tuple[str, Any]]] = {}

    with PARSED_MASTER_LOCK:
        for h_idx, (tpl_hash, pdf_b) in enumerate(hash_to_pdf.items()):
            reader, valid_indices = get_parsed_master_reader(tpl_hash, pdf_b)
            xobjs: list[tuple[str, Any]] = []
            for p_idx, page_i in enumerate(valid_indices):
                xref = page_to_shared_form_xobject(writer, reader.pages[page_i], seen_refs, seen_streams)
                xobjs.append((f"FmM{h_idx}_{p_idx}", xref))
            hash_xobjects[tpl_hash] = xobjs

    version_xobjects = {vid: hash_xobjects[h] for vid, h in vid_to_hash.items()}

    if report_start_pdf:
        writer.append(io.BytesIO(report_start_pdf))

    overlay_css = _build_overlay_css(width_mm, height_mm, font_face_css)
    pool_size = get_worker_pool_size()
    n_chunks = 1 if len(roster) < 12 or pool_size <= 1 else min(pool_size, max(2, math.ceil(len(roster) / 18)))
    roster_chunks = _split_balanced(roster, n_chunks)

    overlay_docs: list[str] = []
    expected_sequence: list[tuple[str, Any]] = []
    fallback_boxes = next(iter(slot_boxes.values()), {})
    for chunk in roster_chunks:
        body_parts: list[str] = []
        for st in chunk:
            svid = str(st.get("version_id") or "")
            ver_xobjs = version_xobjects[svid]
            v_boxes = slot_boxes.get(svid) or fallback_boxes
            body_parts.append(_build_student_overlay_pages_html(st, v_boxes, len(ver_xobjs)))
            expected_sequence.extend(ver_xobjs)
        overlay_docs.append(
            "<!DOCTYPE html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\"/>"
            f"<style>{overlay_css}</style></head><body>{''.join(body_parts)}</body></html>"
        )

    merged_overlays_pdf = render_html_chunks_to_pdf_bytes(overlay_docs)
    ov_reader = pypdf.PdfReader(io.BytesIO(merged_overlays_pdf))
    if len(ov_reader.pages) != len(expected_sequence):
        raise RuntimeError(
            f"عدم تطابق عدد صفحات الطبقة المتغيرة ({len(ov_reader.pages)}) مع المتوقع ({len(expected_sequence)})."
        )

    for ov_page, (xobj_key, xobj_ref) in zip(ov_reader.pages, expected_sequence):
        added_page = writer.add_page(ov_page)
        place_form_xobject_under_page(writer, added_page, xobj_ref, xobj_key)

    if report_end_pdf:
        writer.append(io.BytesIO(report_end_pdf))

    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _resolve_template_aliases(
    templates: Mapping[str, Any], slot_boxes: Mapping[str, Mapping[str, Any]]
) -> tuple[dict[str, str], dict[str, Mapping[str, Any]]]:
    """Expand compact `@alias:<target_vid>` references sent by OMR/shared-layout deduplication."""
    raw = {str(k): str(v) for k, v in templates.items()}
    resolved_tpls: dict[str, str] = {}
    resolved_boxes: dict[str, Mapping[str, Any]] = {str(k): v for k, v in slot_boxes.items()}
    for k, v in raw.items():
        if v.startswith("@alias:"):
            target = v[len("@alias:") :].strip()
            target_html = raw.get(target, "")
            if not target or not target_html.strip():
                raise ValueError(f"مرجع قالب النموذج ({k} ← {target or '؟'}) يشير إلى قالب مفقود أو فارغ.")
            resolved_tpls[k] = target_html
            if k not in resolved_boxes and target in resolved_boxes:
                resolved_boxes[k] = resolved_boxes[target]
        else:
            resolved_tpls[k] = v
    return resolved_tpls, resolved_boxes


def render_vdp_from_request_data(
    *, templates: Mapping[str, Any], slot_boxes: Mapping[str, Mapping[str, Any]],
    roster: Sequence[Mapping[str, Any]], extra_css: str, report_start_html: str,
    report_end_html: str, title: str, width_mm: float, height_mm: float,
    rewrite_fn, html_pdf_fn, cache_reader=None, cache_writer=None,
) -> bytes:
    """High-level entry point called by `envelope_vector_pdf` and `center_print_pipeline`."""
    resolved_tpls, resolved_boxes = _resolve_template_aliases(templates, slot_boxes)
    if any(not str(st.get("version_id") or "").strip() for st in roster):
        raise ValueError("يوجد طلاب في المظروف بدون نموذج اختبار محدد؛ لا يمكن توليد أوراق ناقصة.")
    needed_vids = sorted({str(st.get("version_id") or "").strip() for st in roster})
    missing_vids = [vid for vid in needed_vids if not (resolved_tpls.get(vid) or "").strip()]
    if missing_vids:
        raise ValueError(
            f"قوالب النماذج التالية مفقودة أو فارغة ولا يمكن إتمام التوليد ({len(missing_vids)} نموذج): "
            f"{', '.join(missing_vids[:10])}"
        )

    clean_css = _SCRIPT_STRIP_RE.sub("", extra_css or "")
    clean_start = _SCRIPT_STRIP_RE.sub("", report_start_html or "").strip()
    clean_end = _SCRIPT_STRIP_RE.sub("", report_end_html or "").strip()

    pkt_hasher = hashlib.sha256()
    pkt_hasher.update(f"vdp_pkt_v4|{width_mm}|{height_mm}|{clean_css}|{clean_start}|{clean_end}|".encode("utf-8"))
    for vid in needed_vids:
        pkt_hasher.update(f"{vid}:{resolved_tpls.get(vid, '')}|".encode("utf-8"))
    pkt_hasher.update(json.dumps(list(roster), ensure_ascii=False, sort_keys=True, default=str).encode("utf-8"))
    pkt_hasher.update(json.dumps({v: resolved_boxes.get(v) for v in needed_vids}, sort_keys=True, default=str).encode("utf-8"))
    pkt_key = f"vdppkt_{pkt_hasher.hexdigest()}"

    if cache_reader:
        cached_pkt = cache_reader(pkt_key)
        if cached_pkt:
            return cached_pkt

    uri_cache: dict[str, Optional[str]] = {}
    rewritten_css = rewrite_fn(clean_css, uri_cache)
    rewritten_tpls = {
        vid: rewrite_fn(_SCRIPT_STRIP_RE.sub("", resolved_tpls.get(vid, "")), uri_cache)
        for vid in needed_vids
    }
    norm_roster = []
    for st in roster:
        item = dict(st)
        if item.get("student_photo") and not item.get("student_photo_uri"):
            rewritten_tag = rewrite_fn(f'src="{item["student_photo"]}"', uri_cache)
            if rewritten_tag.startswith('src="') and rewritten_tag.endswith('"'):
                item["student_photo_uri"] = rewritten_tag[5:-1]
        norm_roster.append(item)

    start_pdf = html_pdf_fn(clean_start, extra_css, f"{title}_start", width_mm, height_mm) if clean_start else None
    end_pdf = html_pdf_fn(clean_end, extra_css, f"{title}_end", width_mm, height_mm) if clean_end else None

    pdf_bytes = render_vdp_xobject_packet_pdf(
        rewritten_base_templates=rewritten_tpls,
        slot_boxes=resolved_boxes,
        roster=norm_roster,
        rewritten_css=rewritten_css,
        font_face_css=extract_font_faces_css(rewritten_css),
        width_mm=width_mm,
        height_mm=height_mm,
        title=title,
        report_start_pdf=start_pdf,
        report_end_pdf=end_pdf,
        master_cache_reader=cache_reader,
        master_cache_writer=cache_writer,
    )
    if cache_writer:
        cache_writer(pkt_key, pdf_bytes)
    return pdf_bytes
