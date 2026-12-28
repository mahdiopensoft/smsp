"""
Persistent warm Chromium browser pool for high-speed parallel Vector PDF rendering.

Architecture:
  - Dedicated single daemon thread owning a persistent ProactorEventLoop (Windows)
    or standard asyncio loop (Linux/macOS), so Playwright subprocess creation works
    safely under both WSGI and ASGI (Daphne/Twisted).
  - Lazily launches a small pool of warm headless Chromium processes (default up to 6,
    configurable via VECTOR_PDF_WORKERS) and reuses them across requests (eliminating
    the 2-4s cold browser launch on every envelope).
  - Automatically splits multi-sheet documents across idle browser workers in parallel
    and merges the resulting chunk PDFs in memory with pypdf.
  - Self-healing on disconnected browsers, idle auto-shutdown after 10 minutes to free
    RAM, and clean atexit teardown so no orphan Chromium processes remain.
"""
from __future__ import annotations

import asyncio
import atexit
import io
import logging
import os
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional, Sequence

logger = logging.getLogger(__name__)

_IDLE_SHUTDOWN_SECONDS = 600
_PDF_TIMEOUT_MS = 120_000

_CANDIDATE_EXECUTABLES = (
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
)

_LAUNCH_ARGS = [
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-sync",
    "--disable-default-apps",
    "--no-first-run",
    "--font-render-hinting=none",
]


def find_chromium_executable() -> Optional[str]:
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


def get_worker_pool_size() -> int:
    raw = os.environ.get("VECTOR_PDF_WORKERS")
    if raw:
        try:
            return max(1, min(8, int(raw)))
        except ValueError:
            pass
    cpus = os.cpu_count() or 4
    return max(3, min(6, cpus // 2 or 3))


def merge_pdf_chunks(chunks: Sequence[bytes]) -> bytes:
    """Merge ordered PDF byte buffers into a single Vector PDF in memory."""
    if not chunks:
        raise ValueError("لا توجد صفحات PDF للدمج.")
    if len(chunks) == 1:
        return chunks[0]

    import pypdf

    writer = pypdf.PdfWriter()
    for chunk_bytes in chunks:
        writer.append(io.BytesIO(chunk_bytes))
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


class _BrowserWorker:
    def __init__(self, browser, context) -> None:
        self.browser = browser
        self.context = context

    def is_alive(self) -> bool:
        try:
            return bool(self.browser and self.browser.is_connected())
        except Exception:
            return False

    async def close(self) -> None:
        try:
            if self.context is not None:
                await self.context.close()
        except Exception as exc:
            logger.debug("Ignored browser context close error: %s", exc)
        try:
            if self.browser is not None:
                await self.browser.close()
        except Exception as exc:
            logger.debug("Ignored browser close error: %s", exc)
        self.context = None
        self.browser = None


class _WarmChromiumPool:
    def __init__(self) -> None:
        self._thread_lock = threading.Lock()
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._ready_event = threading.Event()

        # Owned exclusively by the pool's event loop thread:
        self._playwright = None
        self._workers: list[_BrowserWorker] = []
        self._idle_queue: Optional[asyncio.Queue] = None
        self._init_lock: Optional[asyncio.Lock] = None
        self._active_jobs = 0
        self._last_used = 0.0
        self._reaper_task: Optional[asyncio.Task] = None

    def _ensure_loop_started(self) -> asyncio.AbstractEventLoop:
        with self._thread_lock:
            if self._loop is not None and self._thread is not None and self._thread.is_alive():
                return self._loop

            self._ready_event.clear()

            def _runner() -> None:
                loop = asyncio.ProactorEventLoop() if sys.platform == "win32" else asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                self._loop = loop
                self._init_lock = asyncio.Lock()
                self._ready_event.set()
                try:
                    loop.run_forever()
                finally:
                    try:
                        loop.run_until_complete(self._shutdown_browsers())
                        loop.run_until_complete(loop.shutdown_asyncgens())
                    except Exception as exc:
                        logger.debug("Ignored event loop teardown error: %s", exc)
                    asyncio.set_event_loop(None)
                    loop.close()

            self._thread = threading.Thread(target=_runner, name="vector-pdf-pool", daemon=True)
            self._thread.start()

        self._ready_event.wait(timeout=15)
        if self._loop is None:
            raise RuntimeError("تعذر تشغيل حلقة معالجة Chromium للطباعة.")
        return self._loop

    def _launch_kwargs(self) -> dict:
        kwargs: dict = {"headless": True, "args": list(_LAUNCH_ARGS)}
        executable = find_chromium_executable()
        if executable:
            kwargs["executable_path"] = executable
        return kwargs

    async def _spawn_worker(self) -> _BrowserWorker:
        assert self._playwright is not None
        browser = await self._playwright.chromium.launch(**self._launch_kwargs())
        context = await browser.new_context(java_script_enabled=False)
        return _BrowserWorker(browser=browser, context=context)

    async def _ensure_pool_ready(self, needed: int) -> None:
        assert self._init_lock is not None
        target = min(get_worker_pool_size(), max(1, needed))

        async with self._init_lock:
            if self._playwright is None:
                from playwright.async_api import async_playwright

                self._playwright = await async_playwright().start()
                self._idle_queue = asyncio.Queue()
                self._workers = []

            assert self._idle_queue is not None
            missing = target - len(self._workers)
            if missing > 0:
                new_workers = await asyncio.gather(*(self._spawn_worker() for _ in range(missing)))
                for w in new_workers:
                    self._workers.append(w)
                    self._idle_queue.put_nowait(w)

            self._last_used = time.monotonic()
            if self._reaper_task is None or self._reaper_task.done():
                self._reaper_task = asyncio.create_task(self._idle_reaper())

    async def _idle_reaper(self) -> None:
        while True:
            await asyncio.sleep(60)
            if self._active_jobs == 0 and self._workers and (time.monotonic() - self._last_used) >= _IDLE_SHUTDOWN_SECONDS:
                logger.info("Shutting down idle Vector PDF Chromium pool (%d workers).", len(self._workers))
                await self._shutdown_browsers()
                return

    async def _shutdown_browsers(self) -> None:
        workers = list(self._workers)
        self._workers = []
        self._idle_queue = None
        for w in workers:
            await w.close()
        if self._playwright is not None:
            try:
                await self._playwright.stop()
            except Exception as exc:
                logger.debug("Ignored Playwright stop error: %s", exc)
            self._playwright = None

    async def _render_single_on_worker(self, worker: _BrowserWorker, html_doc: str, timeout_ms: int) -> bytes:
        if not worker.is_alive():
            await worker.close()
            fresh = await self._spawn_worker()
            worker.browser = fresh.browser
            worker.context = fresh.context

        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", suffix=".html", encoding="utf-8", delete=False) as tf:
                tf.write(html_doc)
                tmp_path = tf.name

            file_uri = Path(tmp_path).resolve().as_uri()
            page = await worker.context.new_page()
            try:
                await page.goto(file_uri, wait_until="load", timeout=timeout_ms)
                await page.emulate_media(media="print")
                return await page.pdf(
                    prefer_css_page_size=True,
                    print_background=True,
                    margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
                )
            finally:
                await page.close()
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    async def _render_chunks_async(self, html_docs: Sequence[str], timeout_ms: int) -> list[bytes]:
        self._active_jobs += 1
        try:
            await self._ensure_pool_ready(needed=len(html_docs))
            assert self._idle_queue is not None

            async def _run_one(doc: str) -> bytes:
                worker = await self._idle_queue.get()
                try:
                    return await self._render_single_on_worker(worker, doc, timeout_ms)
                except Exception:
                    # Recycle worker cleanly if Chromium crashed mid-render
                    if not worker.is_alive():
                        try:
                            await worker.close()
                            fresh = await self._spawn_worker()
                            worker.browser = fresh.browser
                            worker.context = fresh.context
                        except Exception as recycle_exc:
                            logger.warning("Failed to recycle dead Chromium worker: %s", recycle_exc)
                    raise
                finally:
                    self._last_used = time.monotonic()
                    self._idle_queue.put_nowait(worker)

            return list(await asyncio.gather(*(_run_one(doc) for doc in html_docs)))
        finally:
            self._active_jobs = max(0, self._active_jobs - 1)
            self._last_used = time.monotonic()

    def render_chunks_separate(self, html_docs: Sequence[str], timeout_ms: int = _PDF_TIMEOUT_MS) -> list[bytes]:
        """Render multiple HTML documents in parallel and return one PDF byte buffer per document."""
        if not html_docs:
            raise ValueError("محتوى الطباعة فارغ.")
        loop = self._ensure_loop_started()
        future = asyncio.run_coroutine_threadsafe(self._render_chunks_async(html_docs, timeout_ms), loop)
        return future.result(timeout=(timeout_ms / 1000.0) * max(2, len(html_docs)) + 30)

    def render_chunks(self, html_docs: Sequence[str], timeout_ms: int = _PDF_TIMEOUT_MS) -> bytes:
        chunk_pdfs = self.render_chunks_separate(html_docs, timeout_ms=timeout_ms)
        return merge_pdf_chunks(chunk_pdfs)

    def shutdown(self) -> None:
        with self._thread_lock:
            loop = self._loop
            thread = self._thread
            self._loop = None
            self._thread = None
        if loop is not None and not loop.is_closed():
            try:
                fut = asyncio.run_coroutine_threadsafe(self._shutdown_browsers(), loop)
                fut.result(timeout=10)
            except Exception as exc:
                logger.debug("Ignored pool browser shutdown error: %s", exc)
            try:
                loop.call_soon_threadsafe(loop.stop)
            except Exception as exc:
                logger.debug("Ignored pool loop stop error: %s", exc)
        if thread is not None and thread.is_alive():
            thread.join(timeout=5)


_POOL = _WarmChromiumPool()
atexit.register(_POOL.shutdown)


def render_html_chunks_separate(html_docs: Sequence[str], timeout_ms: int = _PDF_TIMEOUT_MS) -> list[bytes]:
    """Render multiple independent HTML documents concurrently on the warm Chromium pool without merging."""
    return _POOL.render_chunks_separate(html_docs, timeout_ms=timeout_ms)


def render_html_chunks_to_pdf_bytes(html_docs: Sequence[str], timeout_ms: int = _PDF_TIMEOUT_MS) -> bytes:
    """Render one or more full HTML documents in parallel on the warm Chromium pool and merge."""
    return _POOL.render_chunks(html_docs, timeout_ms=timeout_ms)
