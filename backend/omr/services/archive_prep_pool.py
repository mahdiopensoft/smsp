"""Process-based sheet-preparation pool for the archive GPU grading pipeline.

CPU-bound work (disk read, SHA-256 check, JPEG decode, fiducial alignment, bubble crop
extraction) runs in separate OS processes so it scales with CPU cores instead of
fighting for the Python GIL. The GPU micro-batcher and DB writer stay in the parent.

Sizing is automatic and hardware-aware:
    workers = min(cpu_cores - reserve, available_RAM * safety / per_process_MB, hard_cap)
so a bigger machine automatically uses everything it has. Operators can override via
Django settings (or env vars with the same names):
    OMR_GRADING_PREP_WORKERS   fixed worker count (0 / unset = auto)
    OMR_GRADING_PREP_PROC_MB   RAM estimate per worker process (default 250; zero-Django/zero-Torch OpenCV worker)
    OMR_GRADING_PREP_MAX       hard cap on workers (default 64)
    OMR_GRADING_PREP_RESERVE   cores kept free for GPU/DB/web threads (default 2)
    OMR_GRADING_PREP_MEM_FRAC  fraction of *available* RAM the pool may use (default 0.8)
"""

from __future__ import annotations

import hashlib
import logging
import multiprocessing as mp
import os
import threading
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

logger = logging.getLogger("omr.archive_prep_pool")

DEFAULT_PROC_MB = 250
DEFAULT_MAX_WORKERS = 64
DEFAULT_RESERVE_CORES = 2
DEFAULT_MEM_FRACTION = 0.8

_POOL_LOCK = threading.Lock()
_POOL: ProcessPoolExecutor | None = None
_POOL_SIZE = 0

# Per-process state (only populated inside pool workers).
_W_ENGINE: Any = None


def _setting(name: str, default: float) -> float:
    try:
        from django.conf import settings

        val = getattr(settings, name, None)
    except Exception:  # noqa: BLE001 - settings may be unavailable in bare tooling
        val = None
    if val is None:
        val = os.environ.get(name)
    try:
        return float(val) if val not in (None, "") else float(default)
    except (TypeError, ValueError):
        logger.warning("Invalid value for %s=%r — using default %s", name, val, default)
        return float(default)


def available_memory_mb() -> float:
    """Return currently available RAM in MB (psutil, falling back to /proc/meminfo)."""
    try:
        import psutil

        return psutil.virtual_memory().available / (1024 * 1024)
    except ImportError:
        with open("/proc/meminfo", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) / 1024.0
    return 0.0


def plan_prep_workers(requested: int | None = None) -> dict[str, Any]:
    """Compute how many preparation processes this machine can safely run."""
    cores = os.cpu_count() or 1
    fixed = int(_setting("OMR_GRADING_PREP_WORKERS", 0)) if requested is None else int(requested)
    per_proc = max(100.0, _setting("OMR_GRADING_PREP_PROC_MB", DEFAULT_PROC_MB))
    hard_cap = max(1, int(_setting("OMR_GRADING_PREP_MAX", DEFAULT_MAX_WORKERS)))
    reserve = max(0, int(_setting("OMR_GRADING_PREP_RESERVE", DEFAULT_RESERVE_CORES)))
    frac = min(0.95, max(0.1, _setting("OMR_GRADING_PREP_MEM_FRAC", DEFAULT_MEM_FRACTION)))
    avail_mb = available_memory_mb()

    by_cpu = max(1, cores - reserve)
    by_mem = int((avail_mb * frac) // per_proc) if avail_mb > 0 else by_cpu
    auto = max(0, min(by_cpu, by_mem, hard_cap))
    workers = min(fixed, hard_cap) if fixed > 0 else auto
    limited_by = "fixed" if fixed > 0 else ("memory" if by_mem < min(by_cpu, hard_cap) else ("cpu" if by_cpu <= hard_cap else "cap"))
    return {
        "workers": workers, "cpu_cores": cores, "available_mb": round(avail_mb), "per_proc_mb": per_proc,
        "by_cpu": by_cpu, "by_mem": by_mem, "hard_cap": hard_cap, "limited_by": limited_by,
    }


def _worker_init() -> None:
    """Runs once per pool process: single-threaded OpenCV + pure-CPU OMR engine (no Django/PyTorch)."""
    global _W_ENGINE
    import cv2

    cv2.setNumThreads(1)
    from omr.providers.opencv_omr import OpenCVOMREngine

    _W_ENGINE = OpenCVOMREngine()


SHEET_PREP_ERRORS = {
    "SHA_MISMATCH": "فشل التحقق من بصمة الملف (SHA-256) — الصورة تغيّرت بعد الأرشفة.",
    "DECODE_FAILED": "تعذر فك ترميز الصورة المؤرشفة.",
}


def prep_sheet_task(path: str, expected_sha: str, template: dict[str, Any], dpi: int, long_mm: float) -> dict[str, Any]:
    """Pool entry point: runs `prepare_sheet` and strips unused 7 MB RGB `aligned_image` before IPC."""
    res = prepare_sheet(_W_ENGINE, path, expected_sha, template, dpi, long_mm)
    if res.get("ok") and isinstance(res.get("prep"), dict):
        res["prep"]["aligned_image"] = None
    return res


def prepare_sheet(engine: Any, path: str, expected_sha: str, template: dict[str, Any], dpi: int, long_mm: float) -> dict[str, Any]:
    """Read → verify SHA-256 → decode → align → crop. Returns a picklable result dict."""
    import cv2
    import numpy as np

    t_io = time.perf_counter()
    raw = Path(path).read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if expected_sha and sha != expected_sha:
        return {"ok": False, "code": "SHA_MISMATCH", "sha": sha}
    img = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return {"ok": False, "code": "DECODE_FAILED", "sha": sha}
    io_ms = (time.perf_counter() - t_io) * 1000.0

    t_prep = time.perf_counter()
    h, w = img.shape[:2]
    calc_dpi = int(round(max(h, w) / (long_mm / 25.4)))
    eff_dpi = calc_dpi if (72 <= calc_dpi <= 2400) else (dpi or 220)
    tpl = dict(template)
    tpl["expected_scan_dpi"] = eff_dpi
    prep = engine.prepare_sheet_candidates(
        input_data={"image": img},
        context={
            "template": tpl, "dpi": eff_dpi, "include_choice_crops": "none",
            "answer_key": {"mcq_answers": {}, "marks_by_question": {}, "mcq_marks_per_question": 1.0},
        },
    )
    return {
        "ok": True, "prep": prep, "sha": sha, "eff_dpi": eff_dpi,
        "io_ms": io_ms, "prep_ms": (time.perf_counter() - t_prep) * 1000.0,
    }


# Native math libraries must not spawn their own thread teams inside each worker, otherwise N
# processes x M threads oversubscribe the cores (measured: >100% CPU per worker, no scaling).
_SINGLE_THREAD_ENV = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")


def get_prep_pool(requested: int | None = None) -> tuple[ProcessPoolExecutor | None, dict[str, Any]]:
    """Return the shared warm process pool (created lazily), or None if too little RAM/CPU."""
    global _POOL, _POOL_SIZE
    with _POOL_LOCK:
        if _POOL is not None and (requested is None or requested == _POOL_SIZE):
            return _POOL, {"workers": _POOL_SIZE, "reused": True}
    plan = plan_prep_workers(requested)
    want = plan["workers"]
    if want < 2:
        shutdown_prep_pool()
        return None, plan
    with _POOL_LOCK:
        if _POOL is not None and _POOL_SIZE == want:
            return _POOL, plan
        if _POOL is not None:
            _POOL.shutdown(wait=False, cancel_futures=True)
            _POOL = None
        t0 = time.perf_counter()
        for var in _SINGLE_THREAD_ENV:
            os.environ[var] = "1"  # inherited by the spawned workers only; parent libs are already loaded

        _POOL = ProcessPoolExecutor(max_workers=want, mp_context=mp.get_context("spawn"), initializer=_worker_init)
        _POOL_SIZE = want
        # Fail loudly now (not mid-job) if a worker cannot start or initialise Django/engine.
        _POOL.submit(os.getpid).result(timeout=300)
        plan["startup_s"] = round(time.perf_counter() - t0, 2)
        logger.info("Prep pool ready: %s", plan)
        return _POOL, plan


def shutdown_prep_pool() -> None:
    """Release worker processes and their RAM (call when a grading job ends)."""
    global _POOL, _POOL_SIZE
    with _POOL_LOCK:
        if _POOL is not None:
            _POOL.shutdown(wait=True, cancel_futures=True)
            _POOL = None
            _POOL_SIZE = 0
            logger.info("Prep pool shut down.")
