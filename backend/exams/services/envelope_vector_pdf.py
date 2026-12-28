"""
High-speed server-side Vector PDF renderer using a persistent warm Chromium pool.

Features:
  - True vector PDF output (razor-sharp at any zoom, tiny file size vs 300 DPI raster images).
  - Exact CSS @page millimeter sizing (A3 landscape, A4 portrait/landscape, A5 landscape).
  - Parallel multi-browser chunk rendering + in-memory pypdf merge for large envelopes
    (e.g. 110+ student question papers or OMR sheets).
  - Pre-rewrites /fonts/ and /media/ URLs ONCE per unique template instead of per student.
  - Safe: disables JavaScript execution inside Chromium and strips <script> tags.
  - Cached by SHA-256 hash under MEDIA_ROOT/vector_pdf_cache/ for instant repeat downloads/prints.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import time
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

from django.conf import settings

from exams.services.envelope_template_stamper import stamp_student_into_template
from exams.services.vector_pdf_browser_pool import (
    get_worker_pool_size,
    render_html_chunks_to_pdf_bytes,
)

_SCRIPT_TAG_RE = re.compile(r"<script\b[^>]*>.*?</script>", re.IGNORECASE | re.DOTALL)
_ASSET_URL_RE = re.compile(
    r"""(?P<prefix>(?:url\(\s*["']?|(?:xlink:)?href=["']|src=["']))"""
    r"""(?P<origin>(?:https?://(?:127\.0\.0\.1|localhost|\[::1\])(?::\d+)?)?)"""
    r"""(?P<path>/(?:fonts|media|images|assets)/[^"')\s]+|/(?:yemen_eagle_official\.png|yemen_calligraphy\.svg|logo\.png))""",
    re.IGNORECASE,
)
_CACHE_MAX_AGE_SECONDS = 6 * 3600
_MIN_SHEETS_FOR_PARALLEL = 10


def _rewrite_local_asset_urls(content: str, uri_cache: Optional[dict[str, Optional[str]]] = None) -> str:
    """Rewrite relative or localhost /fonts/, /media/, and frontend/public/ URLs to file:// URIs."""
    if not content:
        return ""
    base_dir = Path(settings.BASE_DIR)
    frontend_public = (base_dir.parent / "frontend" / "public").resolve()
    media_root = Path(settings.MEDIA_ROOT).resolve()
    cache = uri_cache if uri_cache is not None else {}

    def _resolve_uri(raw_path: str) -> Optional[str]:
        clean = raw_path.split("?", 1)[0].split("#", 1)[0].lstrip("/")
        if clean in cache:
            return cache[clean]
        if clean.startswith("media/"):
            rel = clean[len("media/"):]
            target = (media_root / rel).resolve()
            try:
                target.relative_to(media_root)
                resolved = target.as_uri() if target.is_file() else None
            except ValueError:
                resolved = None
        else:
            target = (frontend_public / clean).resolve()
            try:
                target.relative_to(frontend_public)
                resolved = target.as_uri() if target.is_file() else None
            except ValueError:
                resolved = None
        cache[clean] = resolved
        return resolved

    def _sub(match: re.Match) -> str:
        resolved = _resolve_uri(match.group("path"))
        if resolved is None:
            return match.group(0)
        return f"{match.group('prefix')}{resolved}"

    return _ASSET_URL_RE.sub(_sub, content)


def _cleanup_old_cache(cache_dir: Path) -> None:
    now = time.time()
    try:
        for fp in cache_dir.glob("*.pdf"):
            if now - fp.stat().st_mtime > _CACHE_MAX_AGE_SECONDS:
                fp.unlink(missing_ok=True)
    except OSError:
        return


def _read_cache(cache_key: str) -> Optional[bytes]:
    cache_file = Path(settings.MEDIA_ROOT) / "vector_pdf_cache" / f"{cache_key}.pdf"
    if cache_file.is_file() and cache_file.stat().st_size > 1000:
        return cache_file.read_bytes()
    return None


def _write_cache(cache_key: str, pdf_bytes: bytes) -> None:
    cache_dir = Path(settings.MEDIA_ROOT) / "vector_pdf_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    _cleanup_old_cache(cache_dir)
    cache_file = cache_dir / f"{cache_key}.pdf"
    tmp_pdf = cache_dir / f"{cache_key}.{int(time.time() * 1000)}.tmp"
    tmp_pdf.write_bytes(pdf_bytes)
    tmp_pdf.replace(cache_file)


def _build_html_doc(title: str, rewritten_css: str, width_mm: Optional[float], height_mm: Optional[float], body: str) -> str:
    size_override = f"@page {{ size: {width_mm}mm {height_mm}mm; margin: 0; }}" if (width_mm and height_mm) else ""
    return (
        "<!DOCTYPE html>"
        '<html lang="ar" dir="rtl">'
        "<head>"
        '<meta charset="utf-8" />'
        f"<title>{title}</title>"
        f"<style>{rewritten_css}\n{size_override}</style>"
        "</head>"
        "<body>"
        f"{body}"
        "</body>"
        "</html>"
    )


def _split_balanced(items: Sequence[Any], max_chunks: int) -> list[list[Any]]:
    total = len(items)
    if total == 0:
        return []
    n_chunks = max(1, min(max_chunks, total))
    base, rem = divmod(total, n_chunks)
    chunks: list[list[Any]] = []
    idx = 0
    for c in range(n_chunks):
        size = base + (1 if c < rem else 0)
        chunks.append(list(items[idx : idx + size]))
        idx += size
    return chunks


def _split_packet_sheet_pages(body_html: str) -> Optional[tuple[str, list[str], str]]:
    """
    Safely split `#print-root > .packet-print-inner` HTML containing top-level
    `<div class="...packet-sheet-page...">...</div>` blocks for parallel OMR/packet rendering.
    Returns (prefix, sheet_blocks, suffix) or None if structure doesn't match cleanly.
    """
    marker_re = re.compile(r'<div\b[^>]*class="[^"]*\bpacket-sheet-page\b[^"]*"[^>]*>', re.IGNORECASE)
    first = marker_re.search(body_html)
    if not first:
        return None

    prefix = body_html[: first.start()]
    pos = first.start()
    blocks: list[str] = []
    tag_re = re.compile(r"<(/?)div\b", re.IGNORECASE)

    while pos < len(body_html):
        m = marker_re.match(body_html, pos)
        if not m:
            break
        depth = 0
        end_pos = -1
        for tm in tag_re.finditer(body_html, m.start()):
            if tm.group(1) == "/":
                depth -= 1
                if depth == 0:
                    close_gt = body_html.find(">", tm.end())
                    if close_gt == -1:
                        return None
                    end_pos = close_gt + 1
                    break
            else:
                depth += 1
        if end_pos == -1:
            return None
        blocks.append(body_html[m.start() : end_pos])
        pos = end_pos
        while pos < len(body_html) and body_html[pos] in " \t\r\n":
            pos += 1

    if len(blocks) < _MIN_SHEETS_FOR_PARALLEL:
        return None
    suffix = body_html[pos:]
    return prefix, blocks, suffix


def _ensure_playwright_installed() -> None:
    try:
        import playwright  # noqa: F401
    except ImportError as exc:
        raise RuntimeError("مكتبة Playwright غير مثبّتة على الخادم.") from exc


def render_envelope_templates_to_vector_pdf(
    templates: Mapping[str, str],
    roster: Sequence[Mapping[str, Any]],
    report_start_html: str = "",
    report_end_html: str = "",
    extra_css: str = "",
    title: str = "Document",
    width_mm: Optional[float] = None,
    height_mm: Optional[float] = None,
    use_cache: bool = True,
) -> bytes:
    """
    Fast parallel Vector PDF generator for unique-version templates + student roster.
    Rewrites local assets ONCE per unique template, splits the roster evenly across
    the warm Chromium worker pool, renders chunks concurrently, and merges with pypdf.
    """
    if not isinstance(templates, Mapping) or not templates:
        raise ValueError("قوالب النماذج الفريدة مفقودة.")
    if not isinstance(roster, Sequence) or isinstance(roster, (str, bytes)) or not roster:
        raise ValueError("قائمة طلاب المظروف فارغة.")

    safe_title = (title or "Document").replace("<", "").replace(">", "")
    safe_css = _SCRIPT_TAG_RE.sub("", extra_css or "")
    safe_start = _SCRIPT_TAG_RE.sub("", str(report_start_html or ""))
    safe_end = _SCRIPT_TAG_RE.sub("", str(report_end_html or ""))

    # Build deterministic SHA-256 cache key before doing any template stamping
    hasher = hashlib.sha256()
    hasher.update(f"v2|{safe_title}|{width_mm}|{height_mm}|".encode("utf-8"))
    hasher.update(safe_css.encode("utf-8"))
    hasher.update(safe_start.encode("utf-8"))
    hasher.update(safe_end.encode("utf-8"))
    for vid in sorted(templates.keys(), key=str):
        hasher.update(str(vid).encode("utf-8"))
        hasher.update(b":")
        hasher.update(str(templates[vid]).encode("utf-8"))
    hasher.update(json.dumps(list(roster), ensure_ascii=False, sort_keys=True, default=str).encode("utf-8"))
    cache_key = hasher.hexdigest()

    if use_cache:
        cached = _read_cache(cache_key)
        if cached is not None:
            return cached

    _ensure_playwright_installed()

    # Rewrite asset URLs ONCE per unique template & CSS (huge CPU win vs 112x scanning)
    uri_cache: dict[str, Optional[str]] = {}
    rewritten_css = _rewrite_local_asset_urls(safe_css, uri_cache)
    rewritten_start = _rewrite_local_asset_urls(safe_start, uri_cache) if safe_start else ""
    rewritten_end = _rewrite_local_asset_urls(safe_end, uri_cache) if safe_end else ""
    rewritten_templates = {
        str(vid): _rewrite_local_asset_urls(_SCRIPT_TAG_RE.sub("", str(tpl_html)), uri_cache)
        for vid, tpl_html in templates.items()
    }

    # Validate all referenced versions up-front
    for student in roster:
        vid = str(student.get("version_id") or "")
        if vid not in rewritten_templates:
            raise ValueError(f"قالب النموذج ({vid}) غير موجود ضمن القوالب المرسلة.")

    pool_size = get_worker_pool_size()
    if len(roster) < _MIN_SHEETS_FOR_PARALLEL or pool_size <= 1:
        student_chunks = [list(roster)]
    else:
        max_chunks = min(pool_size, max(2, math.ceil(len(roster) / 6)))
        student_chunks = _split_balanced(roster, max_chunks)

    html_docs: list[str] = []
    last_idx = len(student_chunks) - 1
    for chunk_idx, chunk_students in enumerate(student_chunks):
        parts: list[str] = ['<div id="print-root"><div class="packet-print-inner">']
        if chunk_idx == 0 and rewritten_start:
            parts.append(rewritten_start)
        for student in chunk_students:
            vid = str(student.get("version_id") or "")
            stamped = stamp_student_into_template(rewritten_templates[vid], student)
            if student.get("student_photo"):
                stamped = _rewrite_local_asset_urls(stamped, uri_cache)
            parts.append(stamped)
        if chunk_idx == last_idx and rewritten_end:
            parts.append(rewritten_end)
        parts.append("</div></div>")
        html_docs.append(_build_html_doc(safe_title, rewritten_css, width_mm, height_mm, "".join(parts)))

    try:
        pdf_bytes = render_html_chunks_to_pdf_bytes(html_docs)
    except Exception as exc:
        raise RuntimeError(f"تعذر توليد ملف PDF عبر Chromium على الخادم: {exc}") from exc

    if use_cache:
        _write_cache(cache_key, pdf_bytes)
    return pdf_bytes


def render_html_to_vector_pdf(
    body_html: str,
    extra_css: str = "",
    title: str = "Document",
    width_mm: Optional[float] = None,
    height_mm: Optional[float] = None,
    use_cache: bool = True,
) -> bytes:
    """
    Render HTML + CSS into a true vector PDF using the warm Chromium pool.
    Automatically parallelizes large packets (>10 .packet-sheet-page blocks, e.g. OMR batches).
    """
    if not body_html or not body_html.strip():
        raise ValueError("محتوى الطباعة فارغ.")

    safe_body = _SCRIPT_TAG_RE.sub("", body_html)
    safe_css = _SCRIPT_TAG_RE.sub("", extra_css or "")
    safe_title = (title or "Document").replace("<", "").replace(">", "")

    cache_key = hashlib.sha256(
        f"v2|{safe_title}|{width_mm}|{height_mm}|{safe_css}|{safe_body}".encode("utf-8")
    ).hexdigest()

    if use_cache:
        cached = _read_cache(cache_key)
        if cached is not None:
            return cached

    _ensure_playwright_installed()

    uri_cache: dict[str, Optional[str]] = {}
    rewritten_css = _rewrite_local_asset_urls(safe_css, uri_cache)
    rewritten_body = _rewrite_local_asset_urls(safe_body, uri_cache)

    pool_size = get_worker_pool_size()
    split_result = _split_packet_sheet_pages(rewritten_body) if pool_size > 1 else None
    if split_result is not None:
        prefix, blocks, suffix = split_result
        max_chunks = min(pool_size, max(2, math.ceil(len(blocks) / 6)))
        block_chunks = _split_balanced(blocks, max_chunks)
        html_docs = [
            _build_html_doc(safe_title, rewritten_css, width_mm, height_mm, f"{prefix}{''.join(chunk)}{suffix}")
            for chunk in block_chunks
        ]
    else:
        html_docs = [_build_html_doc(safe_title, rewritten_css, width_mm, height_mm, rewritten_body)]

    try:
        pdf_bytes = render_html_chunks_to_pdf_bytes(html_docs)
    except Exception as exc:
        raise RuntimeError(f"تعذر توليد ملف PDF عبر Chromium على الخادم: {exc}") from exc

    if use_cache:
        _write_cache(cache_key, pdf_bytes)
    return pdf_bytes


def render_envelope_request_to_vector_pdf(pk: Any, data: Mapping[str, Any]) -> tuple[bytes, str]:
    """Parse DRF request.data for ExamEnvelopeMVS.vector_pdf and return (pdf_bytes, filename)."""
    extra_css = data.get("extra_css") or ""
    title = data.get("title") or f"envelope_{pk}"
    filename = str(data.get("filename") or f"envelope_{pk}.pdf").strip()
    if not filename.lower().endswith(".pdf"):
        filename += ".pdf"

    try:
        w_val = float(data.get("width_mm")) if data.get("width_mm") else None
        h_val = float(data.get("height_mm")) if data.get("height_mm") else None
    except (ValueError, TypeError):
        w_val = h_val = None

    templates = data.get("templates")
    roster = data.get("roster")
    slot_boxes = data.get("slot_boxes")
    if templates and roster and isinstance(slot_boxes, Mapping) and slot_boxes:
        from exams.services.printing.pdf_xobject_overlay import render_vdp_from_request_data
        pdf_bytes = render_vdp_from_request_data(
            templates=templates,
            slot_boxes=slot_boxes,
            roster=roster,
            extra_css=extra_css,
            report_start_html=str(data.get("report_start_html") or ""),
            report_end_html=str(data.get("report_end_html") or ""),
            title=title,
            width_mm=w_val or 420.0,
            height_mm=h_val or 297.0,
            rewrite_fn=_rewrite_local_asset_urls,
            html_pdf_fn=render_html_to_vector_pdf,
            cache_reader=_read_cache,
            cache_writer=_write_cache,
        )
    elif templates and roster:
        pdf_bytes = render_envelope_templates_to_vector_pdf(
            templates=templates,
            roster=roster,
            report_start_html=data.get("report_start_html") or "",
            report_end_html=data.get("report_end_html") or "",
            extra_css=extra_css,
            title=title,
            width_mm=w_val,
            height_mm=h_val,
        )
    else:
        pdf_bytes = render_html_to_vector_pdf(
            body_html=data.get("html") or "",
            extra_css=extra_css,
            title=title,
            width_mm=w_val,
            height_mm=h_val,
        )
    return pdf_bytes, filename
