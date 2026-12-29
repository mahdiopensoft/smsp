"""Selectable AI inference runner for archive_gpu_pipeline (`dual`, `cascade`, `cnn_only`, `yolo_only`).

Zero modifications to legacy `ai_verification.py` or `pipeline_engine.py`.
"""

from __future__ import annotations

import threading
from typing import Any

VALID_ENGINE_MODES = ("dual", "cascade", "cnn_only", "yolo_only")
_GPU_INFER_LOCK = threading.Lock()


def _run_yolo_chunked(ai_verifier: Any, crops: list, chunk_size: int = 128) -> list[dict[str, Any]]:
    yolo = getattr(ai_verifier, "yolo_verifier", None)
    if yolo is None:
        raise RuntimeError("النموذج الثاني غير محمّل على هذا الجهاز.")
    out: list[dict[str, Any]] = []
    for start in range(0, len(crops), chunk_size):
        part = yolo.predict_batch(crops[start : start + chunk_size])
        for offset, item in enumerate(part):
            item["crop_index"] = start + offset
        out.extend(part)
    return out


def _fuse_single_pair(idx: int, y_res: dict[str, Any], c_res: dict[str, Any]) -> dict[str, Any]:
    """Same arbitration contract as Dual Consensus (CNN 5-class veto protects half_filled/crossed/erased)."""
    y_ok = bool(y_res.get("detection_succeeded", True))
    y_lbl = str(y_res.get("label", "unknown")).lower()
    y_conf = float(y_res.get("confidence", 0.0))
    c_lbl = str(c_res.get("label", "unknown")).lower()
    c_conf = float(c_res.get("confidence", 0.0))
    c_ent = float(c_res.get("entropy", 0.0))

    meta = {
        "yolo_label": y_lbl if y_ok else "no_detection",
        "yolo_confidence": round(y_conf, 4),
        "cnn_label": c_lbl,
        "cnn_confidence": round(c_conf, 4),
        "cnn_entropy": round(c_ent, 4),
    }
    if (not y_ok) or y_lbl in ("unknown", "unclassified") or y_conf < 0.25:
        out = dict(c_res)
        out["crop_index"] = idx
        out["dual_consensus"] = {**meta, "status": "cnn_fallback"}
        return out
    if y_lbl == c_lbl:
        out = dict(y_res)
        out["crop_index"] = idx
        out["confidence"] = round(max(y_conf, (y_conf + c_conf) / 2.0), 4)
        out["dual_consensus"] = {**meta, "status": "agreed"}
        return out
    if c_lbl in ("half_filled", "crossed", "erased") and c_conf >= 0.72 and c_ent <= 1.15:
        out = dict(c_res)
        out["crop_index"] = idx
        out["needs_review"] = True
        out["dual_consensus"] = {**meta, "status": "cnn_specialist_override"}
        return out
    if {y_lbl, c_lbl} == {"filled", "empty"} and c_conf >= 0.72:
        out = dict(c_res)
        out["crop_index"] = idx
        out["label"] = "half_filled"
        out["needs_review"] = True
        out["dual_consensus"] = {**meta, "status": "contradiction_review"}
        return out
    out = dict(c_res)
    out["crop_index"] = idx
    out["dual_consensus"] = {**meta, "status": "cascade_cnn_kept"}
    return out


def _needs_escalation(pred: dict[str, Any]) -> bool:
    lbl = str(pred.get("label") or "").lower()
    conf = float(pred.get("confidence") or 0.0)
    ent = float(pred.get("normalized_entropy") or 0.0)
    if lbl in ("half_filled", "crossed", "erased", "unknown", "unclassified"):
        return True
    if conf < 0.92 or ent > 0.45:
        return True
    return bool(pred.get("needs_review"))


def run_batch_inference(
    ai_verifier: Any,
    crops: list,
    *,
    engine_mode: str = "dual",
) -> tuple[list[dict[str, Any]], int]:
    """Run selected inference mode over a batch of bubble crops (GPU-serialized across threads)."""
    if not crops:
        return [], 0
    with _GPU_INFER_LOCK:
        return _run_batch_inference_unlocked(ai_verifier, crops, engine_mode=engine_mode)


def _run_batch_inference_unlocked(
    ai_verifier: Any,
    crops: list,
    *,
    engine_mode: str = "dual",
) -> tuple[list[dict[str, Any]], int]:
    """Internal inference implementation called under `_GPU_INFER_LOCK`."""
    mode = engine_mode if engine_mode in VALID_ENGINE_MODES else "dual"

    if mode == "cnn_only":
        if not getattr(ai_verifier, "is_cnn_ready", False):
            raise RuntimeError("النموذج الأول غير محمّل على هذا الجهاز.")
        return ai_verifier._predict_batch_cnn(crops), 0  # noqa: SLF001

    if mode == "yolo_only":
        if not getattr(ai_verifier, "is_yolo_ready", False):
            raise RuntimeError("النموذج الثاني غير محمّل على هذا الجهاز.")
        return _run_yolo_chunked(ai_verifier, crops, chunk_size=128), len(crops)

    if mode == "cascade":
        if not getattr(ai_verifier, "is_cnn_ready", False):
            raise RuntimeError("النموذج الأول غير محمّل لتشغيل التحليل الهرمي.")
        cnn_preds = ai_verifier._predict_batch_cnn(crops)  # noqa: SLF001
        esc_indices = [i for i, p in enumerate(cnn_preds) if _needs_escalation(p)]
        if not esc_indices or not getattr(ai_verifier, "is_yolo_ready", False):
            return cnn_preds, 0
        esc_crops = [crops[i] for i in esc_indices]
        yolo_preds = _run_yolo_chunked(ai_verifier, esc_crops, chunk_size=128)
        fused = list(cnn_preds)
        for orig_idx, y_res in zip(esc_indices, yolo_preds):
            fused[orig_idx] = _fuse_single_pair(orig_idx, y_res, cnn_preds[orig_idx])
        return fused, len(esc_indices)

    # Default: full dual consensus
    return ai_verifier.predict_batch(crops), len(crops)
