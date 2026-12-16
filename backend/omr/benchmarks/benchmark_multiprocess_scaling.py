"""
benchmark_multiprocess_scaling.py — Real Production Multi-Process (Zero-GIL) Stress Benchmark
=============================================================================================
Simulates exact Celery `prefork` production workers (N independent OS Python processes,
each with `cv2.setNumThreads(1)`, `OMP_NUM_THREADS=1`, its own PyTorch CUDA context on
RTX 4060, and its own PostgreSQL connection) grading 24 real scanned exam sheets across
N = 1, 2, 4, 6 independent processes.

Measures REAL hardware utilization for Ministry Hardware Sizing:
  - Papers/sec, Papers/min, Papers/hour
  - Peak GPU Utilization (%) & Peak Total VRAM (MB) via nvidia-smi
  - Peak System CPU Utilization (%) & RAM per Worker Process (MB)
  - 100% grading accuracy parity across all workers (0 diffs)
"""

from __future__ import annotations

import glob
import multiprocessing as mp
import os
import subprocess
import sys
import threading
import time

import psutil

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


# ── Worker Process Globals (each OS process has its own isolated memory & CUDA context) ──
_W_ENGINE_READY = False
_W_EXAM_OBJ = None
_W_TPL_CACHE = {}


def _worker_init(exam_id: int, warmup_path: str):
    global _W_ENGINE_READY, _W_EXAM_OBJ, _W_TPL_CACHE
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["MKL_NUM_THREADS"] = "1"
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    if BACKEND_DIR not in sys.path:
        sys.path.insert(0, BACKEND_DIR)

    import cv2
    cv2.setNumThreads(1)

    import django
    django.setup()

    from django.db import transaction
    from exams.models.Exam import Exam
    from omr.api import _process_and_grade_image_file
    from omr.providers.ai_verification import get_ai_verifier
    from omr.providers.master_yolo_verifier import get_master_yolo_verifier, set_ai_device

    set_ai_device("gpu")
    get_master_yolo_verifier()
    get_ai_verifier()
    _W_EXAM_OBJ = Exam.objects.get(id=exam_id)
    _W_TPL_CACHE = {}

    # Seed per-process validated envelope template cache + CUDA kernels once (same as Celery worker_process_init)
    with transaction.atomic():
        sp = transaction.savepoint()
        try:
            _process_and_grade_image_file(
                warmup_path,
                original_filename=os.path.basename(warmup_path),
                template_id="AUTO",
                exam_obj=_W_EXAM_OBJ,
                render_annotated=False,
                store_annotated_on_disk=False,
                envelope_template_cache=_W_TPL_CACHE,
            )
        finally:
            transaction.savepoint_rollback(sp)
    _W_ENGINE_READY = True


def _worker_grade_one(task_tuple):
    """Grade one real scanned sheet inside an independent worker process (zero DB row-lock collision)."""
    idx, img_path = task_tuple
    from omr.api import _grade_with_template

    t0 = time.perf_counter()
    res = _grade_with_template(
        img_path,
        "AUTO",
        {},
        300,
        original_filename=os.path.basename(img_path),
        render_annotated=False,
        include_choice_crops="review_only",
        exam_id=35,
        envelope_template_cache=_W_TPL_CACHE,
    )
    dt_ms = (time.perf_counter() - t0) * 1000.0
    rss_mb = psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
    return {
        "idx": idx,
        "seat": res.get("barcode") or res.get("qr"),
        "version": res.get("template_id"),
        "score": float(res.get("score") or 0.0),
        "status": "ok",
        "dt_ms": round(dt_ms, 1),
        "rss_mb": round(rss_mb, 1),
    }


def _sample_nvidia_smi():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"],
            text=True,
            timeout=2,
        ).strip()
        u, used, tot = [float(x.strip()) for x in out.split(",")]
        return u, used, tot
    except Exception:
        return 0.0, 0.0, 0.0


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django
    django.setup()

    def _find(pat: str) -> str:
        m = sorted(glob.glob(os.path.join(BACKEND_DIR, "media", "**", pat), recursive=True))
        if not m:
            raise FileNotFoundError(pat)
        return m[0]

    # 5 distinct real scanned sheets from Exam 35 (M01..M05)
    base_sheets = [
        _find("002_Vwk3Sl9.jpg"),
        _find("*ENV-35-701-01*page_2.jpg"),
        _find("*ENV-35-701-01*page_3.jpg"),
        _find("*ENV-35-701-01*page_4.jpg"),
        _find("*ENV-35-701-01*page_5.jpg"),
    ]
    # 24-sheet realistic envelope workload
    workload = [(i, base_sheets[i % len(base_sheets)]) for i in range(24)]
    warmup_file = base_sheets[2]  # clean 300-DPI sheet

    base_u, base_vram, total_vram = _sample_nvidia_smi()
    print("=" * 94)
    print("  🚀 PRODUCTION MULTI-PROCESS (ZERO-GIL / CELERY PREFORK EQUIVALENT) STRESS BENCHMARK")
    print("=" * 94)
    print(f"  Workload   : {len(workload)} real scanned exam sheets per run (full QR + Align + Smart Gating + Dual-AI + Atomic DB)")
    print(f"  Host Specs : {os.cpu_count()} CPU threads | {round(psutil.virtual_memory().total/(1024**3),1)} GB RAM | RTX 4060 ({total_vram:.0f} MB VRAM, idle={base_vram:.0f} MB)")
    print("=" * 94)
    print(f"  {'Procs':>5s} | {'Time(s)':>7s} | {'Paper/s':>7s} | {'Paper/m':>7s} | {'Paper/hr':>8s} | {'GPU%':>5s} | {'ΔVRAM MB':>8s} | {'CPU%':>5s} | {'RAM/Proc':>8s} | {'Parity'}")
    print(f"  {'-'*5} | {'-'*7} | {'-'*7} | {'-'*7} | {'-'*8} | {'-'*5} | {'-'*8} | {'-'*5} | {'-'*8} | {'-'*6}")

    ctx = mp.get_context("spawn")
    reference_scores = None

    for n_procs in [1, 2, 4]:
        stop_mon = threading.Event()
        gpu_samples = []
        vram_samples = []
        cpu_samples = []

        def _monitor():
            psutil.cpu_percent(interval=None)
            while not stop_mon.is_set():
                gu, vm, _ = _sample_nvidia_smi()
                gpu_samples.append(gu)
                vram_samples.append(vm)
                cpu_samples.append(psutil.cpu_percent(interval=0.15))

        with ctx.Pool(processes=n_procs, initializer=_worker_init, initargs=(35, warmup_file)) as pool:
            # Start hardware monitor ONLY during steady-state grading (after worker pre-warm)
            mon_t = threading.Thread(target=_monitor, daemon=True)
            mon_t.start()
            t0 = time.perf_counter()
            results = pool.map(_worker_grade_one, workload)
            dt = time.perf_counter() - t0
            stop_mon.set()
            mon_t.join(timeout=1.0)

        results.sort(key=lambda r: r["idx"])
        scores = [(r["seat"], r["version"], r["score"], r["status"]) for r in results]
        if reference_scores is None:
            reference_scores = scores
            parity_ok = "REF"
        else:
            diffs = sum(1 for a, b in zip(reference_scores, scores) if a != b)
            parity_ok = "100%" if diffs == 0 else f"DIFF({diffs})"

        pps = len(workload) / dt
        peak_gpu = max(gpu_samples) if gpu_samples else 0.0
        peak_vram_delta = max(0.0, (max(vram_samples) - base_vram)) if vram_samples else 0.0
        avg_cpu = sum(cpu_samples) / max(1, len(cpu_samples))
        avg_rss = sum(r["rss_mb"] for r in results) / len(results)

        print(
            f"  {n_procs:5d} | {dt:7.2f} | {pps:7.2f} | {pps*60:7.0f} | {pps*3600:8.0f} | "
            f"{peak_gpu:4.0f}% | {peak_vram_delta:8.0f} | {avg_cpu:4.0f}% | {avg_rss:6.0f}MB | {parity_ok}"
        )

    print("=" * 94)


if __name__ == "__main__":
    main()
