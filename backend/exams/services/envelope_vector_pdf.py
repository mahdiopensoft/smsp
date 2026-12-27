"""
High-speed server-side Vector PDF renderer using Playwright + local Chrome/Chromium/Edge.

Features:
  - True vector PDF output (razor-sharp at any zoom, tiny file size vs 300 DPI raster images).
  - Exact CSS @page millimeter sizing (A3 landscape, A4 portrait/landscape, A5 landscape).
  - Offline-first: rewrites /fonts/... and /media/... URLs to local file:// paths via temp HTML.
  - Safe: disables JavaScript execution inside Chromium and strips <script> tags.
  - Cached by SHA-256 hash under MEDIA_ROOT/vector_pdf_cache/ for instant repeat downloads/prints.
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import re
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

from django.conf import settings

_SCRIPT_TAG_RE = re.compile(r"<script\b[^>]*>.*?</script>", re.IGNORECASE | re.DOTALL)
_BROWSER_LOCK = threading.Lock()
_CACHE_MAX_AGE_SECONDS = 6 * 3600

_CANDIDATE_EXECUTABLES = (
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
)


def _find_chromium_executable() -> Optional[str]:
    env_bin = os.environ.get("CHROME_EXECUTABLE") or os.environ.get("PLAYWRIGHT_CHROME_PATH")
    if env_bin and os.path.isfile(env_bin):
        return env_bin
    for path in _CANDIDATE_EXECUTABLES:
        if os.path.isfile(path):
            return path
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge"):
        found = shutil.which(name)
        if found:
            return found
    return None


def _rewrite_local_asset_urls(content: str) -> str:
    """Rewrite relative or localhost /fonts/, /media/, and frontend/public/ URLs to file:// URIs."""
    base_dir = Path(settings.BASE_DIR)
    frontend_public = (base_dir.parent / "frontend" / "public").resolve()
    media_root = Path(settings.MEDIA_ROOT).resolve()

    def _to_file_uri(attr_prefix: str, raw_path: str) -> Optional[str]:
        clean = raw_path.split("?", 1)[0].split("#", 1)[0].lstrip("/")
        if clean.startswith("media/"):
            rel = clean[len("media/"):]
            target = (media_root / rel).resolve()
            try:
                target.relative_to(media_root)
            except ValueError:
                return None
            return f"{attr_prefix}{target.as_uri()}" if target.is_file() else None
        target = (frontend_public / clean).resolve()
        try:
            target.relative_to(frontend_public)
        except ValueError:
            return None
        return f"{attr_prefix}{target.as_uri()}" if target.is_file() else None

    pattern = re.compile(
        r"""(?P<prefix>(?:url\(\s*["']?|(?:xlink:)?href=["']|src=["']))"""
        r"""(?P<origin>(?:https?://(?:127\.0\.0\.1|localhost|\[::1\])(?::\d+)?)?)"""
        r"""(?P<path>/(?:fonts|media|images|assets)/[^"')\s]+|/(?:yemen_eagle_official\.png|yemen_calligraphy\.svg|logo\.png))""",
        re.IGNORECASE,
    )

    def _sub(match: re.Match) -> str:
        prefix = match.group("prefix")
        path = match.group("path")
        replaced = _to_file_uri(prefix, path)
        return replaced if replaced is not None else match.group(0)

    return pattern.sub(_sub, content)


def _cleanup_old_cache(cache_dir: Path) -> None:
    now = time.time()
    try:
        for fp in cache_dir.glob("*.pdf"):
            if now - fp.stat().st_mtime > _CACHE_MAX_AGE_SECONDS:
                fp.unlink(missing_ok=True)
    except OSError:
        return


def _render_file_uri_to_pdf_bytes(file_uri: str, launch_kwargs: dict) -> bytes:
    """Run Playwright in an isolated worker thread with ProactorEventLoop on Windows.

    Daphne/Twisted configures a SelectorEventLoop policy on Windows, which raises
    NotImplementedError on asyncio.create_subprocess_exec() inside Playwright.
    Running async_playwright() on a dedicated ProactorEventLoop avoids touching
    the process-wide event loop policy and works safely under both WSGI and ASGI.
    """
    from playwright.async_api import async_playwright

    result: dict = {}

    async def _run() -> bytes:
        async with async_playwright() as p:
            browser = await p.chromium.launch(**launch_kwargs)
            try:
                context = await browser.new_context(java_script_enabled=False)
                page = await context.new_page()
                await page.goto(file_uri, wait_until="load", timeout=60000)
                await page.emulate_media(media="print")
                return await page.pdf(
                    prefer_css_page_size=True,
                    print_background=True,
                    margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
                )
            finally:
                await browser.close()

    def _worker() -> None:
        loop = asyncio.ProactorEventLoop() if sys.platform == "win32" else asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result["pdf"] = loop.run_until_complete(_run())
        except BaseException as exc:
            result["error"] = exc
        finally:
            try:
                loop.run_until_complete(loop.shutdown_asyncgens())
            finally:
                asyncio.set_event_loop(None)
                loop.close()

    worker = threading.Thread(target=_worker, name="playwright-vector-pdf", daemon=True)
    worker.start()
    worker.join()

    if "error" in result:
        raise result["error"]
    return result["pdf"]


def render_html_to_vector_pdf(
    body_html: str,
    extra_css: str = "",
    title: str = "Document",
    width_mm: Optional[float] = None,
    height_mm: Optional[float] = None,
    use_cache: bool = True,
) -> bytes:
    """
    Render HTML + CSS into a true vector PDF using Playwright/Chromium.
    Raises RuntimeError with a clear Arabic-friendly message if Chromium/Playwright is unavailable.
    """
    if not body_html or not body_html.strip():
        raise ValueError("محتوى الطباعة فارغ.")

    safe_body = _SCRIPT_TAG_RE.sub("", body_html)
    safe_css = _SCRIPT_TAG_RE.sub("", extra_css or "")
    safe_title = (title or "Document").replace("<", "").replace(">", "")

    cache_key = hashlib.sha256(
        f"{safe_title}|{width_mm}|{height_mm}|{safe_css}|{safe_body}".encode("utf-8")
    ).hexdigest()
    cache_dir = Path(settings.MEDIA_ROOT) / "vector_pdf_cache"
    cache_file = cache_dir / f"{cache_key}.pdf"

    if use_cache and cache_file.is_file() and cache_file.stat().st_size > 1000:
        return cache_file.read_bytes()

    try:
        import playwright  # noqa: F401
    except ImportError as exc:
        raise RuntimeError("مكتبة Playwright غير مثبّتة على الخادم.") from exc

    rewritten_body = _rewrite_local_asset_urls(safe_body)
    rewritten_css = _rewrite_local_asset_urls(safe_css)

    size_override = ""
    if width_mm and height_mm:
        size_override = f"@page {{ size: {width_mm}mm {height_mm}mm; margin: 0; }}"

    full_doc = (
        "<!DOCTYPE html>"
        '<html lang="ar" dir="rtl">'
        "<head>"
        '<meta charset="utf-8" />'
        f"<title>{safe_title}</title>"
        f"<style>{rewritten_css}\n{size_override}</style>"
        "</head>"
        "<body>"
        f"{rewritten_body}"
        "</body>"
        "</html>"
    )

    executable = _find_chromium_executable()
    launch_kwargs = {
        "headless": True,
        "args": [
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--disable-gpu",
            "--disable-extensions",
            "--disable-background-networking",
            "--font-render-hinting=none",
        ],
    }
    if executable:
        launch_kwargs["executable_path"] = executable

    tmp_html_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".html", encoding="utf-8", delete=False) as tf:
            tf.write(full_doc)
            tmp_html_path = tf.name

        file_uri = Path(tmp_html_path).resolve().as_uri()
        with _BROWSER_LOCK:
            pdf_bytes = _render_file_uri_to_pdf_bytes(file_uri, launch_kwargs)
    except Exception as exc:
        raise RuntimeError(f"تعذر توليد ملف PDF عبر Chromium على الخادم: {exc}") from exc
    finally:
        if tmp_html_path and os.path.exists(tmp_html_path):
            try:
                os.unlink(tmp_html_path)
            except OSError:
                pass

    if use_cache:
        cache_dir.mkdir(parents=True, exist_ok=True)
        _cleanup_old_cache(cache_dir)
        tmp_pdf = cache_dir / f"{cache_key}.tmp"
        tmp_pdf.write_bytes(pdf_bytes)
        tmp_pdf.replace(cache_file)

    return pdf_bytes
