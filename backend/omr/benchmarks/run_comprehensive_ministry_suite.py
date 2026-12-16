"""
run_comprehensive_ministry_suite.py — Master Production Verification & 50-Sheet Stress Benchmark.

Verifies:
  1. 100% Grading Parity (0 diffs across all 92 questions of #112 and #109) of the new
     Producer–Consumer GPU-Batching Pipeline vs `baseline_before_optimization.json`.
  2. Real 50-Sheet End-to-End Stress Benchmark with live GPU/VRAM/CPU/RAM hardware telemetry
     (measuring exact sheets/sec, sheets/min, sheets/hour, sheets/8h-shift, sheets/24h-day).
  3. Saves immutable JSON benchmark artifact for the Ministry Server Specification Report.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()

import psutil
from django.db import transaction

from exams.models.Exam import Exam
from omr.providers.ai_verification import get_ai_verifier
from omr.services.batch.processing.pipeline_engine import run_gpu_batched_pipeline


BASELINE_PATH = BASE_DIR / "omr" / "benchmarks" / "baseline_before_optimization.json"
OUT_JSON_PATH = BASE_DIR / "omr" / "benchmarks" / "comprehensive_ministry_benchmark_results.json"
IMG_DIR = BASE_DIR / "media" / "uploads" / "original" / "2026" / "12"

IMG_112 = IMG_DIR / "أوراق_الإجابة_القران_الكريم_ENV-35-701-01_5_أوراق_A5_1_page_3.jpg"
IMG_109 = IMG_DIR / "002_Vwk3Sl9.jpg"
IMG_P2 = IMG_DIR / "أوراق_الإجابة_القران_الكريم_ENV-35-701-01_5_أوراق_A5_1_page_2.jpg"
IMG_P4 = IMG_DIR / "أوراق_الإجابة_القران_الكريم_ENV-35-701-01_5_أوراق_A5_1_page_4.jpg"
IMG_P5 = IMG_DIR / "أوراق_الإجابة_القران_الكريم_ENV-35-701-01_5_أوراق_A5_1_page_5.jpg"


class HardwareSampler:
    """Samples real GPU util%, VRAM MB, CPU%, and Process RAM MB every 200ms."""

    def __init__(self, interval_s: float = 0.2):
        self.interval_s = interval_s
        self._stop = threading.Event()
        self._thread = None
        self.gpu_utils = []
        self.vram_mbs = []
        self.cpu_pcts = []
        self.ram_mbs = []
        self._proc = psutil.Process(os.getpid())

    def _poll_nvidia(self):
        try:
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits"],
                timeout=1.0,
                text=True,
            ).strip()
            if out:
                first_line = out.splitlines()[0]
                u_str, m_str = [x.strip() for x in first_line.split(",")[:2]]
                return float(u_str), float(m_str)
        except Exception:
            pass
        return None, None

    def _run(self):
        psutil.cpu_percent(interval=None)
        while not self._stop.is_set():
            g_u, g_m = self._poll_nvidia()
            if g_u is not None:
                self.gpu_utils.append(g_u)
                self.vram_mbs.append(g_m)
            self.cpu_pcts.append(psutil.cpu_percent(interval=None))
            self.ram_mbs.append(self._proc.memory_info().rss / (1024 * 1024))
            self._stop.wait(self.interval_s)

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> dict:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)
        return {
            "gpu_util_avg_pct": round(sum(self.gpu_utils) / len(self.gpu_utils), 1) if self.gpu_utils else 0.0,
            "gpu_util_peak_pct": round(max(self.gpu_utils), 1) if self.gpu_utils else 0.0,
            "vram_peak_mb": round(max(self.vram_mbs), 1) if self.vram_mbs else 0.0,
            "cpu_avg_pct": round(sum(self.cpu_pcts) / len(self.cpu_pcts), 1) if self.cpu_pcts else 0.0,
            "cpu_peak_pct": round(max(self.cpu_pcts), 1) if self.cpu_pcts else 0.0,
            "proc_ram_peak_mb": round(max(self.ram_mbs), 1) if self.ram_mbs else 0.0,
        }


def _verify_parity(exam_obj: Exam) -> dict:
    print("\n" + "=" * 72)
    print("1) 100% GRADING PARITY CHECK (Producer-Consumer GPU-Batcher vs Baseline)")
    print("=" * 72)
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))

    pair_images = [
        (IMG_112.name, IMG_112.read_bytes()),
        (IMG_109.name, IMG_109.read_bytes()),
    ]
    summaries, metrics = run_gpu_batched_pipeline(
        extracted_images=pair_images,
        exam_obj=exam_obj,
        batch_record=None,
        template_id="AUTO",
        dpi=300,
        render_annotated=False,
        skip_blank_pages=True,
        cpu_workers=2,
        db_workers=1,
        gpu_batch_max_crops=128,
        gpu_batch_wait_ms=15.0,
        persist_to_db=True,
        dry_run_rollback=True,
    )

    diffs = []
    # baseline["sheets"] is a dict keyed by "sheet_112_clean_m03" / "sheet_109_complex_m01" or list
    b_sheets = baseline.get("sheets") or {}
    if isinstance(b_sheets, dict):
        b_list = list(b_sheets.values())
    else:
        b_list = list(b_sheets)

    # Match by seat_number
    base_by_seat = {str(s.get("seat_number")): s for s in b_list}
    checked_questions = 0
    for summ in summaries:
        seat = str(summ.get("seat_number"))
        ref = base_by_seat.get(seat)
        if not ref:
            diffs.append(f"Seat {seat} not found in baseline!")
            continue
        if abs(float(summ["score"]) - float(ref["score"])) > 1e-6:
            diffs.append(f"Seat {seat} score mismatch: got {summ['score']} vs baseline {ref['score']}")
        if abs(float(summ["max_score"]) - float(ref["max_score"])) > 1e-6:
            diffs.append(f"Seat {seat} max_score mismatch: got {summ['max_score']} vs baseline {ref['max_score']}")

        ref_qs = {str(q["q"]): q for q in (ref.get("frozen_questions") or [])}
        got_qs = {str(q.get("question_id")): q for q in (summ.get("_questions") or [])}
        for q_id, rq in ref_qs.items():
            checked_questions += 1
            gq = got_qs.get(q_id)
            if not gq:
                diffs.append(f"Seat {seat} Q{q_id}: missing")
                continue
            for field_name in ("marked_choice", "bubble_state", "is_correct", "marks_awarded", "needs_review"):
                rv = rq.get(field_name)
                gv = gq.get(field_name)
                if rv != gv:
                    diffs.append(f"Seat {seat} Q{q_id} {field_name}: got {gv!r} vs baseline {rv!r}")

    print(f"   Checked questions: {checked_questions} | Diffs: {len(diffs)} | GPU batches: {metrics.gpu_batches_executed}")
    if diffs:
        for d in diffs[:10]:
            print("   DIFF:", d)
    else:
        print("   PASS: 100% EXACT PARITY (0 diffs across all 92 questions!)")

    return {
        "checked_questions": checked_questions,
        "diffs_count": len(diffs),
        "diffs": diffs[:20],
        "passed": len(diffs) == 0 and checked_questions == 92,
    }


def _throughput_projections(sps: float) -> dict:
    return {
        "sheets_per_sec": round(sps, 2),
        "sheets_per_min": round(sps * 60.0, 1),
        "sheets_per_hour": int(round(sps * 3600.0)),
        "sheets_per_8h_shift": int(round(sps * 3600.0 * 8.0)),
        "sheets_per_24h_day": int(round(sps * 3600.0 * 24.0)),
    }


def _run_stress_config(
    label: str,
    exam_obj: Exam,
    images: list,
    cpu_workers: int,
    db_workers: int,
    gpu_batch_max_crops: int = 128,
    gpu_batch_wait_ms: float = 12.0,
) -> dict:
    print(f"\n--- Running [{label}] ({len(images)} sheets, CPU={cpu_workers}, DB={db_workers}, GPU_MaxCrops={gpu_batch_max_crops}) ---")
    sampler = HardwareSampler(interval_s=0.2)
    sampler.start()
    summaries, metrics = run_gpu_batched_pipeline(
        extracted_images=images,
        exam_obj=exam_obj,
        batch_record=None,
        template_id="AUTO",
        dpi=300,
        render_annotated=False,
        skip_blank_pages=True,
        cpu_workers=cpu_workers,
        db_workers=db_workers,
        gpu_batch_max_crops=gpu_batch_max_crops,
        gpu_batch_wait_ms=gpu_batch_wait_ms,
        persist_to_db=True,
        dry_run_rollback=True,
    )
    hw = sampler.stop()
    proj = _throughput_projections(metrics.sheets_per_sec)
    print(
        f"   Wall: {metrics.wall_seconds:.2f}s | Speed: {proj['sheets_per_sec']} sh/s "
        f"({proj['sheets_per_min']} sh/min | {proj['sheets_per_hour']:,} sh/hr | "
        f"{proj['sheets_per_8h_shift']:,} sh/8h | {proj['sheets_per_24h_day']:,} sh/24h)"
    )
    print(
        f"   Outcomes: completed={metrics.completed}, review={metrics.needs_review}, failed={metrics.failed} | "
        f"GPU batches={metrics.gpu_batches_executed} (avg {metrics.avg_crops_per_gpu_batch} crops/batch, "
        f"{metrics.avg_gpu_batch_ms}ms/batch)"
    )
    print(
        f"   Stage Avgs: CPU_prep={metrics.avg_cpu_prep_ms}ms | DB_write={metrics.avg_db_write_ms}ms | "
        f"HW: GPU={hw['gpu_util_avg_pct']}% (peak {hw['gpu_util_peak_pct']}%), "
        f"VRAM={hw['vram_peak_mb']}MB, CPU={hw['cpu_avg_pct']}%, RAM={hw['proc_ram_peak_mb']}MB"
    )
    return {
        "label": label,
        "sheets_count": len(images),
        "cpu_workers": cpu_workers,
        "db_workers": db_workers,
        "gpu_batch_max_crops": gpu_batch_max_crops,
        "wall_seconds": metrics.wall_seconds,
        "throughput": proj,
        "outcomes": {
            "processed": metrics.processed_sheets,
            "completed": metrics.completed,
            "needs_review": metrics.needs_review,
            "failed": metrics.failed,
            "locked": metrics.locked,
        },
        "gpu_batching": {
            "gpu_batches_executed": metrics.gpu_batches_executed,
            "total_crops_batched": metrics.total_crops_batched,
            "avg_crops_per_gpu_batch": metrics.avg_crops_per_gpu_batch,
            "avg_gpu_batch_ms": metrics.avg_gpu_batch_ms,
        },
        "stage_avgs_ms": {
            "cpu_prep_ms": metrics.avg_cpu_prep_ms,
            "db_write_ms": metrics.avg_db_write_ms,
        },
        "hardware": hw,
    }


def main():
    exam_obj = Exam.objects.filter(id=35, is_deleted=False).first()
    if not exam_obj:
        raise RuntimeError("Exam 35 not found in database!")

    # Warmup AI models once before timing
    print("Warming up YOLOv8 + ResNet CNN v5.1b on GPU...")
    get_ai_verifier()

    parity_res = _verify_parity(exam_obj)
    if not parity_res["passed"]:
        raise SystemExit(f"PARITY FAILED with {parity_res['diffs_count']} diffs! Aborting benchmark.")

    # Build realistic 50-sheet Ministry envelope mix:
    # 80% clean sheets (pages 2,3,4,5) + 20% complex inverted/ambiguous sheets (#109)
    clean_pool = [p for p in (IMG_112, IMG_P2, IMG_P4, IMG_P5) if p.exists()]
    clean_bytes = [(p.name, p.read_bytes()) for p in clean_pool]
    complex_bytes = (IMG_109.name, IMG_109.read_bytes())

    mixed_50 = []
    for i in range(50):
        if i % 5 == 4:
            mixed_50.append((f"sheet_{i+1:02d}_complex_{complex_bytes[0]}", complex_bytes[1]))
        else:
            cname, cdata = clean_bytes[i % len(clean_bytes)]
            mixed_50.append((f"sheet_{i+1:02d}_clean_{cname}", cdata))

    print("\n" + "=" * 72)
    print("2) 50-SHEET REAL PRODUCTION STRESS BENCHMARK (80% Clean + 20% Complex)")
    print("=" * 72)

    runs = []
    # Config A: 1 CPU -> 1 GPU -> 1 DB (Sequential Pipeline Reference on 20 sheets to save time, exact per-sheet rate)
    runs.append(_run_stress_config("Sequential_1CPU_1GPU_1DB (20sh)", exam_obj, mixed_50[:20], cpu_workers=1, db_workers=1, gpu_batch_max_crops=64, gpu_batch_wait_ms=2.0))
    # Config B: 4 CPU -> 1 GPU Batcher -> 2 DB Workers (50 sheets)
    runs.append(_run_stress_config("Pipeline_4CPU_1GPU_2DB (50sh)", exam_obj, mixed_50, cpu_workers=4, db_workers=2, gpu_batch_max_crops=128, gpu_batch_wait_ms=12.0))
    # Config C: 6 CPU -> 1 GPU Batcher -> 2 DB Workers (50 sheets)
    runs.append(_run_stress_config("Pipeline_6CPU_1GPU_2DB (50sh)", exam_obj, mixed_50, cpu_workers=6, db_workers=2, gpu_batch_max_crops=128, gpu_batch_wait_ms=12.0))

    # Pure-clean 50-sheet run (optimal envelope scenario where all sheets are clean)
    clean_50 = [
        (f"clean_{i+1:02d}_{clean_bytes[i % len(clean_bytes)][0]}", clean_bytes[i % len(clean_bytes)][1])
        for i in range(50)
    ]
    runs.append(_run_stress_config("Pipeline_4CPU_1GPU_2DB_CleanOnly (50sh)", exam_obj, clean_50, cpu_workers=4, db_workers=2, gpu_batch_max_crops=128, gpu_batch_wait_ms=12.0))

    payload = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "machine": {
            "cpu_logical_threads": os.cpu_count(),
            "ram_total_gb": round(psutil.virtual_memory().total / (1024 ** 3), 1),
        },
        "parity": parity_res,
        "stress_runs": runs,
    }
    OUT_JSON_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved full benchmark report JSON to: {OUT_JSON_PATH}")


if __name__ == "__main__":
    main()
