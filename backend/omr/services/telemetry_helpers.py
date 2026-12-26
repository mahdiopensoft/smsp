"""Safe hardware & runtime telemetry helpers for OMR monitoring endpoints.

Prevents HTTP 500 crashes on CPU-only or headless environments where PyTorch,
CUDA drivers, or OpenCV may be missing or fail to initialize, while reporting
real technical diagnostics instead of swallowing errors silently.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict

logger = logging.getLogger("omr.telemetry")


def _load_card_json(path: str) -> Dict[str, Any]:
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except Exception as exc:
        logger.warning("Failed to load model card %s: %s", path, exc)
        return {"card_error": f"{type(exc).__name__}: {exc}"}


def get_safe_yolo_runtime() -> Dict[str, Any]:
    """Return active YOLO runtime info without crashing if torch/cv2 is unavailable."""
    try:
        from omr.providers.master_yolo_verifier import _GLOBAL_MASTER_YOLO
    except Exception as exc:
        logger.warning("YOLO runtime import failed (falling back to status report): %s", exc)
        return {
            "loaded": False,
            "note": "verifier_unavailable",
            "error": f"{type(exc).__name__}: {exc}",
        }
    if _GLOBAL_MASTER_YOLO is None:
        return {"loaded": False, "note": "lazy_not_loaded_yet"}
    try:
        return _GLOBAL_MASTER_YOLO.get_runtime_info()
    except Exception as exc:
        logger.warning("Failed to inspect YOLO runtime info: %s", exc)
        return {
            "loaded": False,
            "note": "runtime_info_failed",
            "error": f"{type(exc).__name__}: {exc}",
        }


def get_safe_hardware_info() -> Dict[str, Any]:
    """Inspect PyTorch/CUDA hardware safely, returning explicit CPU/error details."""
    info: Dict[str, Any] = {
        "torch_available": False,
        "cuda_available": False,
        "active_device": "cpu",
        "device_name": "CPU",
        "cuda_version": None,
        "total_vram_mb": 0,
        "allocated_vram_mb": 0,
        "reserved_vram_mb": 0,
        "cpu_threads": os.cpu_count() or 1,
    }
    try:
        import torch
        info["torch_available"] = True
        info["cuda_version"] = getattr(torch.version, "cuda", None)
    except Exception as exc:
        logger.warning("PyTorch unavailable for AI metrics endpoint: %s", exc)
        info["error"] = f"{type(exc).__name__}: {exc}"
        return info

    try:
        from omr.providers.master_yolo_verifier import resolve_ai_device
        active_dev = resolve_ai_device()
    except Exception as exc:
        logger.warning("resolve_ai_device failed, defaulting to CPU: %s", exc)
        active_dev = "cpu"
        info["error"] = f"{type(exc).__name__}: {exc}"

    info["active_device"] = active_dev
    if active_dev.startswith("cuda"):
        try:
            info["cuda_available"] = True
            info["device_name"] = torch.cuda.get_device_name(0)
            info["total_vram_mb"] = round(torch.cuda.get_device_properties(0).total_memory / (1024 * 1024), 1)
            info["allocated_vram_mb"] = round(torch.cuda.memory_allocated(0) / (1024 * 1024), 1)
            info["reserved_vram_mb"] = round(torch.cuda.memory_reserved(0) / (1024 * 1024), 1)
        except Exception as exc:
            logger.warning("CUDA device query failed, reporting CPU fallback: %s", exc)
            info["cuda_available"] = False
            info["active_device"] = "cpu"
            info["device_name"] = "CPU"
            info["error"] = f"{type(exc).__name__}: {exc}"
    return info


def build_ai_metrics_cards(providers_dir: str) -> Dict[str, Dict[str, Any]]:
    return {
        "primary_yolo": _load_card_json(os.path.join(providers_dir, "master_omr_yolo.pt.card.json")),
        "auxiliary_cnn": _load_card_json(os.path.join(providers_dir, "omr_bubble_cnn_v2.pt.card.json")),
    }
