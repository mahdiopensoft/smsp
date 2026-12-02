"""
telemetry.py — Stage-Level Performance Profiler & Live Bottleneck Monitor
=========================================================================
Lightweight, thread-safe, zero-DB-overhead telemetry for high-volume OMR.
Tracks exact per-stage latency (ms), P50/P95/Max percentiles, throughput
(sheets/sec), and automatically pinpoints the slowest pipeline stage.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from contextlib import contextmanager
from typing import Any, Deque, Dict, Iterator, List, Optional

STANDARD_STAGES = (
    "read_ms",
    "qr_detect_ms",
    "alignment_ms",
    "crop_ms",
    "ai_inference_ms",
    "decision_ms",
    "rendering_ms",
    "db_commit_ms",
)


class StageTimer:
    """Context-manager timer that records wall-clock milliseconds per stage."""

    def __init__(self) -> None:
        self._start = time.perf_counter()
        self.timings: Dict[str, float] = {}

    @contextmanager
    def stage(self, name: str) -> Iterator[None]:
        t0 = time.perf_counter()
        try:
            yield
        finally:
            elapsed = (time.perf_counter() - t0) * 1000.0
            self.timings[name] = round(self.timings.get(name, 0.0) + elapsed, 2)

    def add(self, name: str, ms: float) -> None:
        self.timings[name] = round(self.timings.get(name, 0.0) + float(ms), 2)

    def merge(self, other: Dict[str, float]) -> None:
        for k, v in (other or {}).items():
            if isinstance(v, (int, float)):
                self.timings[k] = round(float(v), 2)

    def total_ms(self) -> float:
        return round((time.perf_counter() - self._start) * 1000.0, 2)

    def to_dict(self) -> Dict[str, float]:
        out = dict(self.timings)
        out["total_ms"] = self.total_ms()
        return out


def _percentile(sorted_vals: List[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return round(sorted_vals[0], 2)
    idx = (len(sorted_vals) - 1) * (p / 100.0)
    lo = int(idx)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = idx - lo
    return round(sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac, 2)


class OMRTelemetryStore:
    """Thread-safe rolling-window telemetry aggregator for OMR grading."""

    def __init__(self, max_window: int = 5000) -> None:
        self._lock = threading.Lock()
        self._records: Deque[Dict[str, Any]] = deque(maxlen=max_window)
        self._total_sheets: int = 0
        self._failed_sheets: int = 0
        self._review_sheets: int = 0
        self._total_crops_ai: int = 0
        self._started_at: float = time.time()

    def record(
        self,
        timings: Dict[str, float],
        *,
        crops_sent_to_ai: int = 0,
        status: str = "completed",
        device: str = "unknown",
        sheet_id: Optional[str] = None,
    ) -> None:
        """Record a single sheet's execution profile."""
        now = time.time()
        entry: Dict[str, Any] = {
            "ts": now,
            "status": status,
            "device": device,
            "crops_sent_to_ai": int(crops_sent_to_ai),
            "sheet_id": sheet_id,
            "timings": {k: round(float(v), 2) for k, v in timings.items() if isinstance(v, (int, float))},
        }
        with self._lock:
            self._records.append(entry)
            self._total_sheets += 1
            self._total_crops_ai += int(crops_sent_to_ai)
            if status == "failed":
                self._failed_sheets += 1
            elif status == "needs_review":
                self._review_sheets += 1

    def reset(self) -> None:
        """Clear rolling metrics (used before clean benchmark/production runs)."""
        with self._lock:
            self._records.clear()
            self._total_sheets = 0
            self._failed_sheets = 0
            self._review_sheets = 0
            self._total_crops_ai = 0
            self._started_at = time.time()

    def snapshot(self) -> Dict[str, Any]:
        """Return live latency percentiles, throughput, and bottleneck diagnosis."""
        with self._lock:
            records = list(self._records)
            total_sheets = self._total_sheets
            failed_sheets = self._failed_sheets
            review_sheets = self._review_sheets
            total_crops_ai = self._total_crops_ai
            started_at = self._started_at

        window_n = len(records)
        if window_n == 0:
            return {
                "total_sheets": 0,
                "window_size": 0,
                "failed_sheets": 0,
                "review_sheets": 0,
                "throughput_sheets_per_sec": 0.0,
                "effective_capacity_per_hour": 0,
                "avg_crops_per_sheet": 0.0,
                "bottleneck_stage": None,
                "stages": {},
                "uptime_sec": round(time.time() - started_at, 1),
            }

        totals = sorted(
            float(r["timings"].get("total_pipeline_ms") or r["timings"].get("total_ms") or 0.0)
            for r in records
        )
        avg_total_ms = sum(totals) / window_n
        sum_total_sec = sum(totals) / 1000.0
        wall_span = max(records[-1]["ts"] - records[0]["ts"], sum_total_sec, 0.001)

        # Effective single-worker rate based on measured per-sheet processing time
        single_worker_sps = round(1000.0 / avg_total_ms, 2) if avg_total_ms > 0 else 0.0
        wall_sps = round(window_n / wall_span, 2) if window_n > 1 else single_worker_sps

        stage_stats: Dict[str, Dict[str, float]] = {}
        bottleneck_stage: Optional[str] = None
        bottleneck_avg = -1.0

        all_stage_keys = list(STANDARD_STAGES)
        for r in records:
            for k in r["timings"].keys():
                if k not in all_stage_keys and k not in ("total_ms", "total_pipeline_ms", "engine_ms"):
                    all_stage_keys.append(k)

        for stage_key in all_stage_keys:
            vals = sorted(float(r["timings"][stage_key]) for r in records if stage_key in r["timings"])
            if not vals:
                continue
            avg_v = round(sum(vals) / len(vals), 2)
            share_pct = round((avg_v / avg_total_ms) * 100.0, 1) if avg_total_ms > 0 else 0.0
            stage_stats[stage_key] = {
                "avg_ms": avg_v,
                "p50_ms": _percentile(vals, 50),
                "p95_ms": _percentile(vals, 95),
                "max_ms": round(vals[-1], 2),
                "share_pct": share_pct,
                "samples": len(vals),
            }
            if avg_v > bottleneck_avg:
                bottleneck_avg = avg_v
                bottleneck_stage = stage_key

        return {
            "total_sheets": total_sheets,
            "window_size": window_n,
            "failed_sheets": failed_sheets,
            "review_sheets": review_sheets,
            "review_rate_pct": round((review_sheets / total_sheets) * 100.0, 2) if total_sheets else 0.0,
            "total_ms": {
                "avg_ms": round(avg_total_ms, 2),
                "p50_ms": _percentile(totals, 50),
                "p95_ms": _percentile(totals, 95),
                "max_ms": round(totals[-1], 2),
            },
            "throughput_sheets_per_sec": single_worker_sps,
            "observed_wall_sheets_per_sec": wall_sps,
            "effective_capacity_per_hour": int(single_worker_sps * 3600),
            "avg_crops_per_sheet": round(total_crops_ai / total_sheets, 1) if total_sheets else 0.0,
            "last_device": records[-1].get("device", "unknown"),
            "bottleneck_stage": bottleneck_stage,
            "stages": stage_stats,
            "uptime_sec": round(time.time() - started_at, 1),
        }


_GLOBAL_TELEMETRY = OMRTelemetryStore()


def get_telemetry_store() -> OMRTelemetryStore:
    """Return the process-wide OMRTelemetryStore singleton."""
    return _GLOBAL_TELEMETRY
