"""
progress.py — Real (server-side, event-driven) per-sheet / per-stage batch progress.
=================================================================================
Every value exposed here is produced by actual pipeline events — never by a
client-side timer. The grading pipeline emits stage transitions through a
`stage_callback(stage_name)` hook:

    extract  → validating & decompressing uploads (ZIP / PDF / TIFF)
    align    → template + QR/Barcode detection and fiducial alignment
    ai       → bubble cropping, Smart Gating, YOLOv8 + ResNet inference, decision matrix
    save     → student matching, answer-key re-scoring, atomic DB + raw-scan storage

Storage backend: Django cache (process-local LocMem in dev; MUST be Redis in
multi-worker production so polling requests hitting another worker see the same state).
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
import time
from typing import Any, Dict, Optional

from django.core.cache import cache

CACHE_PREFIX = "omr:batch_progress:"
logger = logging.getLogger("omr.progress")
CACHE_TTL_SECONDS = 60 * 60  # 1 hour
_PROGRESS_DIR = os.path.join(tempfile.gettempdir(), "omr_batch_progress_ipc")
STAGE_ORDER = ("extract", "align", "ai", "save")
STAGE_LABELS_AR = {
    "extract": "تغذية وسحب الأوراق",
    "align": "محاذاة الزوايا والباركود",
    "ai": "الذكاء الاصطناعي OMR",
    "save": "المطابقة وحفظ النتائج",
    "done": "اكتملت المعالجة",
}
_MAX_TOKEN_LEN = 64


def _cache_key(token: str) -> str:
    return f"{CACHE_PREFIX}{token}"


def sanitize_token(token: Any) -> Optional[str]:
    if not token:
        return None
    tok = str(token).strip()
    if not tok or len(tok) > _MAX_TOKEN_LEN:
        return None
    if not all(c.isalnum() or c in "-_" for c in tok):
        return None
    return tok


def _is_process_local_cache() -> bool:
    try:
        from django.conf import settings
        backend = str((getattr(settings, "CACHES", {}) or {}).get("default", {}).get("BACKEND", "")).lower()
        if "locmem" in backend or "dummy" in backend:
            return True
        if backend:
            return False
    except Exception as exc:
        logger.debug("Cache backend inspection fallback: %s", exc)
    cls_name = type(cache).__name__.lower()
    return "locmem" in cls_name or "dummy" in cls_name


def _ipc_file_path(tok: str) -> str:
    return os.path.join(_PROGRESS_DIR, f"{tok}.json")


def _write_progress(tok: str, payload: Dict[str, Any]) -> None:
    if _is_process_local_cache():
        try:
            os.makedirs(_PROGRESS_DIR, mode=0o700, exist_ok=True)
            target = _ipc_file_path(tok)
            tmp_path = f"{target}.{os.getpid()}.{threading.get_ident()}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False)
            os.replace(tmp_path, target)
            return
        except OSError:
            pass
    cache.set(_cache_key(tok), payload, CACHE_TTL_SECONDS)


def get_progress(token: str) -> Optional[Dict[str, Any]]:
    tok = sanitize_token(token)
    if not tok:
        return None
    if _is_process_local_cache():
        target = _ipc_file_path(tok)
        try:
            if os.path.exists(target):
                if (time.time() - os.path.getmtime(target)) > CACHE_TTL_SECONDS:
                    try:
                        os.unlink(target)
                    except OSError:
                        pass
                    return None
                with open(target, "r", encoding="utf-8") as fh:
                    return json.load(fh)
        except Exception as exc:
            logger.debug("Progress IPC read fallback for %s: %s", tok, exc)
    return cache.get(_cache_key(tok))


class BatchProgressTracker:
    """Thread-safe progress publisher. A tracker with no token is a zero-cost no-op."""

    def __init__(self, token: Optional[str], *, user_id: Optional[int] = None):
        self.token = sanitize_token(token)
        self._lock = threading.Lock()
        self._stage_started_at: Optional[float] = None
        self._current_stage: Optional[str] = None
        self._state: Dict[str, Any] = {
            "token": self.token,
            "user_id": user_id,
            "status": "running",
            "stage": "extract",
            "stage_label": STAGE_LABELS_AR["extract"],
            "stage_index": 0,
            "batch_id": None,
            "source_total_pages": 0,
            "total_sheets": 0,
            "current_index": 0,
            "current_filename": "",
            "done_sheets": 0,
            "completed": 0,
            "needs_review": 0,
            "failed": 0,
            "locked": 0,
            "skipped_blank": 0,
            "rejected_files": 0,
            "percent": 0.0,
            "stage_totals_ms": {s: 0.0 for s in STAGE_ORDER},
            "stage_counts": {s: 0 for s in STAGE_ORDER},
            "last_sheet_stage_ms": {},
            "started_at": time.time(),
            "updated_at": time.time(),
            "finished_at": None,
            "elapsed_ms": 0.0,
            "sheets_per_sec": 0.0,
            "message": "",
        }
        self._sheet_stage_ms: Dict[str, float] = {}
        self._publish()

    @property
    def enabled(self) -> bool:
        return self.token is not None

    # ── internal ──────────────────────────────────────────────────────────
    def _publish(self) -> None:
        if not self.enabled:
            return
        now = time.time()
        st = self._state
        st["updated_at"] = now
        st["elapsed_ms"] = round((now - st["started_at"]) * 1000.0, 1)
        total = int(st["total_sheets"] or 0)
        done = int(st["done_sheets"] or 0)
        st["percent"] = round((done / total) * 100.0, 1) if total > 0 else 0.0
        elapsed_s = max(now - st["started_at"], 1e-6)
        st["sheets_per_sec"] = round(done / elapsed_s, 3) if done else 0.0
        _write_progress(self.token, dict(st))

    def _close_current_stage(self) -> None:
        if self._current_stage and self._stage_started_at is not None:
            dt_ms = (time.perf_counter() - self._stage_started_at) * 1000.0
            stg = self._current_stage
            self._sheet_stage_ms[stg] = round(self._sheet_stage_ms.get(stg, 0.0) + dt_ms, 1)
            self._state["stage_totals_ms"][stg] = round(self._state["stage_totals_ms"].get(stg, 0.0) + dt_ms, 1)
            self._state["stage_counts"][stg] = int(self._state["stage_counts"].get(stg, 0)) + 1
        self._current_stage = None
        self._stage_started_at = None

    def _enter_stage(self, stage: str) -> None:
        self._close_current_stage()
        self._current_stage = stage
        self._stage_started_at = time.perf_counter()
        self._state["stage"] = stage
        self._state["stage_label"] = STAGE_LABELS_AR.get(stage, stage)
        self._state["stage_index"] = STAGE_ORDER.index(stage) if stage in STAGE_ORDER else len(STAGE_ORDER)

    # ── public API ────────────────────────────────────────────────────────
    def start_extraction(self) -> None:
        if not self.enabled:
            return
        with self._lock:
            self._enter_stage("extract")
            self._publish()

    def set_extra(self, **fields: Any) -> None:
        if not self.enabled:
            return
        with self._lock:
            self._state.update(fields)
            self._publish()

    def extraction_finished(self, *, source_total_pages: int, rejected_files: int, batch_id: Any) -> None:
        if not self.enabled:
            return
        with self._lock:
            self._close_current_stage()
            self._state["source_total_pages"] = int(source_total_pages)
            self._state["total_sheets"] = int(source_total_pages)
            self._state["rejected_files"] = int(rejected_files)
            self._state["batch_id"] = batch_id
            self._publish()

    def begin_sheet(self, *, source_index: int, filename: str) -> None:
        if not self.enabled:
            return
        with self._lock:
            self._sheet_stage_ms = {}
            self._state["current_index"] = int(source_index)
            self._state["current_filename"] = filename
            self._enter_stage("align")
            self._publish()

    def stage_callback(self, stage: str) -> None:
        """Hook invoked from inside the real grading pipeline (engine / api / save)."""
        if not self.enabled or stage not in STAGE_ORDER:
            return
        with self._lock:
            if stage != self._current_stage:
                self._enter_stage(stage)
                self._publish()

    def finish_sheet(self, outcome_type: str) -> None:
        if not self.enabled:
            return
        with self._lock:
            self._close_current_stage()
            st = self._state
            if outcome_type == "skipped_blank":
                st["skipped_blank"] += 1
                st["total_sheets"] = max(0, int(st["total_sheets"]) - 1)
            else:
                st["done_sheets"] += 1
                key = {
                    "completed": "completed",
                    "needs_review": "needs_review",
                    "failed": "failed",
                    "locked": "locked",
                }.get(outcome_type, "failed")
                st[key] += 1
                st["last_sheet_stage_ms"] = dict(self._sheet_stage_ms)
            self._publish()

    def finish(self, *, status: str, batch_id: Any = None, message: str = "") -> None:
        if not self.enabled:
            return
        with self._lock:
            self._close_current_stage()
            st = self._state
            st["status"] = status
            st["stage"] = "done"
            st["stage_label"] = STAGE_LABELS_AR["done"]
            st["stage_index"] = len(STAGE_ORDER)
            if batch_id is not None:
                st["batch_id"] = batch_id
            st["message"] = message
            st["finished_at"] = time.time()
            self._publish()
