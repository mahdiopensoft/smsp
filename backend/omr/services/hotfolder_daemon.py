"""
hotfolder_daemon.py — Industrial Server-Side OMR Hot-Folder Ingestion Engine
============================================================================
Replaces brittle browser-tab FileSystemAccess polling with a crash-safe,
idempotent server-side folder watcher designed for high-speed Ministry scanners
(Kodak / Fujitsu / Canon 300 DPI multi-page PDF / TIFF / ZIP / JPG).

Directory Lifecycle:
  <watch_dir>/
    ├── inbox/       <- High-speed scanners drop raw PDF/TIFF/ZIP/JPG here
    ├── processing/  <- Atomic lock while being graded (after size-stability check)
    ├── done/        <- Successfully graded files archived by date (+ duplicates/)
    ├── failed/      <- Quarantined corrupt/unreadable files + .error.json sidecar
    └── state/       <- processed_hashes.json (SHA-256 idempotency) + history.jsonl
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import threading
import time
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile

logger = logging.getLogger("omr.hotfolder")

SUPPORTED_EXTENSIONS = {".pdf", ".tif", ".tiff", ".zip", ".jpg", ".jpeg", ".png", ".bmp", ".webp"}
_HOTFOLDER_LOCK = threading.Lock()


def get_default_hotfolder_dir() -> Path:
    env_dir = os.environ.get("OMR_HOTFOLDER_DIR", "").strip()
    if env_dir:
        return Path(env_dir)
    media_root = Path(getattr(settings, "MEDIA_ROOT", ".") or ".")
    return media_root / "omr_hotfolder"


class HotFolderService:
    """
    Crash-safe, SHA-256 idempotent server-side Hot-Folder processor that delegates
    100% of grading to the unified batch_service.process_batch_uploads pipeline.
    """

    def __init__(self, watch_dir: Optional[str | Path] = None):
        self.root = Path(watch_dir) if watch_dir else get_default_hotfolder_dir()
        self.inbox = self.root / "inbox"
        self.processing = self.root / "processing"
        self.done = self.root / "done"
        self.failed = self.root / "failed"
        self.state_dir = self.root / "state"
        self.hashes_file = self.state_dir / "processed_hashes.json"
        self.history_file = self.state_dir / "history.jsonl"
        self.config_file = self.state_dir / "config.json"
        self.ensure_layout()

    def ensure_layout(self) -> None:
        for d in (self.inbox, self.processing, self.done, self.failed, self.state_dir):
            d.mkdir(parents=True, exist_ok=True)

    # ── Config & Ledger Persistence ──────────────────────────────────────────

    def load_config(self) -> Dict[str, Any]:
        default_cfg = {
            "watch_dir": str(self.root),
            "default_exam_id": None,
            "default_template_id": "AUTO",
            "dpi": 300,
            "mode": "scan_only",
            "poll_interval_sec": 3,
            "stability_wait_sec": 0.4,
        }
        if self.config_file.exists():
            try:
                saved = json.loads(self.config_file.read_text(encoding="utf-8"))
                default_cfg.update({k: v for k, v in saved.items() if v is not None or k == "default_exam_id"})
            except Exception:
                pass
        return default_cfg

    def save_config(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        cfg = self.load_config()
        allowed = {"default_exam_id", "default_template_id", "dpi", "poll_interval_sec", "stability_wait_sec"}
        for k, v in updates.items():
            if k in allowed:
                cfg[k] = v
        self.config_file.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
        return cfg

    def _load_hashes(self) -> Dict[str, Dict[str, Any]]:
        if not self.hashes_file.exists():
            return {}
        try:
            return json.loads(self.hashes_file.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _save_hashes(self, ledger: Dict[str, Dict[str, Any]]) -> None:
        tmp = self.hashes_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(ledger, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.hashes_file)

    def _append_history(self, entry: Dict[str, Any]) -> None:
        with open(self.history_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    # ── File Safety Helpers ──────────────────────────────────────────────────

    @staticmethod
    def compute_sha256(path: Path) -> str:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()

    @staticmethod
    def is_file_stable(path: Path, wait_sec: float = 0.35) -> bool:
        try:
            if not path.is_file():
                return False
            s1 = path.stat().st_size
            if s1 <= 0:
                return False
            if wait_sec > 0:
                time.sleep(wait_sec)
            s2 = path.stat().st_size
            return s1 == s2 and s2 > 0
        except OSError:
            return False

    def _safe_move(self, src: Path, dst_dir: Path) -> Path:
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst = dst_dir / src.name
        if dst.exists():
            ts = datetime.now().strftime("%H%M%S_%f")
            dst = dst_dir / f"{src.stem}_{ts}{src.suffix}"
        shutil.move(str(src), str(dst))
        return dst

    # ── Core Sweep Engine ────────────────────────────────────────────────────

    def sweep_once(
        self,
        *,
        exam_id: Optional[int] = None,
        template_id: Optional[str] = None,
        dpi: Optional[int] = None,
        mode: Optional[str] = None,
        max_files: int = 25,
        request_user=None,
        skip_stability_wait: bool = False,
    ) -> Dict[str, Any]:
        """
        Perform one atomic, thread-safe sweep of inbox/.
        `mode='scan_only'` routes sheets into the hierarchical archive without grading;
        `mode='grade'` delegates directly to batch_service.process_batch_uploads.
        """
        if not _HOTFOLDER_LOCK.acquire(blocking=False):
            return {"status": "busy", "message": "يوجد مسح قيد التنفيذ حالياً في مجلد الخادم", "processed": []}

        try:
            cfg = self.load_config()
            eff_exam_id = exam_id if exam_id is not None else cfg.get("default_exam_id")
            eff_tpl_id = template_id or cfg.get("default_template_id") or "AUTO"
            eff_dpi = int(dpi or cfg.get("dpi") or 300)
            eff_mode = (mode or cfg.get("mode") or "grade").strip().lower()
            wait_sec = 0.0 if skip_stability_wait else float(cfg.get("stability_wait_sec", 0.35))

            candidates = sorted(
                [
                    p for p in self.inbox.rglob("*")
                    if p.is_file()
                    and not any(part.startswith(".") for part in p.relative_to(self.inbox).parts)
                    and not p.name.endswith(".part")
                    and not p.name.endswith(".tmp")
                    and p.suffix.lower() in SUPPORTED_EXTENSIONS
                ],
                key=lambda p: p.stat().st_mtime,
            )[:max_files]

            if not candidates:
                return {"status": "idle", "files_found": 0, "processed": [], "duplicates": [], "failed": []}

            from omr.services.batch_service import process_batch_uploads

            ledger = self._load_hashes()
            day_tag = datetime.now().strftime("%Y%m%d")
            processed_records: List[Dict[str, Any]] = []
            duplicate_records: List[Dict[str, Any]] = []
            failed_records: List[Dict[str, Any]] = []

            for src_path in candidates:
                if not self.is_file_stable(src_path, wait_sec=wait_sec):
                    continue

                file_hash = self.compute_sha256(src_path)
                if file_hash in ledger:
                    dup_dst = self._safe_move(src_path, self.done / "duplicates" / day_tag)
                    rec = {
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                        "filename": src_path.name,
                        "sha256": file_hash[:16],
                        "status": "duplicate_skipped",
                        "archived_to": str(dup_dst),
                        "original_processed_at": ledger[file_hash].get("processed_at"),
                    }
                    duplicate_records.append(rec)
                    self._append_history(rec)
                    logger.info("HotFolder skipped duplicate file %s (sha256=%s)", src_path.name, file_hash[:12])
                    continue

                proc_path = self._safe_move(src_path, self.processing)
                t0 = time.perf_counter()
                try:
                    raw_bytes = proc_path.read_bytes()
                    uploaded = SimpleUploadedFile(proc_path.name, raw_bytes)
                    if eff_mode == "scan_only":
                        from exams.models.Exam import Exam as ExamModel
                        from omr.services.scan_archive_service import ingest_scan_batch

                        exam_obj = ExamModel.objects.filter(pk=eff_exam_id, is_deleted=False).first()
                        if not exam_obj:
                            raise ValueError(f"لا يوجد اختبار معتمد بالمعرف ({eff_exam_id}) لمجلد السحب.")
                        http_code, arch_res = ingest_scan_batch(
                            exam=exam_obj,
                            uploaded_files=[uploaded],
                            intake_mode="hotfolder",
                            dpi=eff_dpi,
                            user=request_user,
                            source_label="hotfolder_daemon",
                        )
                        if http_code >= 400:
                            raise RuntimeError(arch_res.get("message") or "فشل فرز وأرشفة الملف.")
                        batch_res = {
                            "summary": {
                                "total_processed": int(arch_res.get("archived_count", 0)),
                                "needs_review_count": int(arch_res.get("quarantined_count", 0)),
                            },
                            "errors": arch_res.get("rejected_files", []),
                        }
                    else:
                        batch_res = process_batch_uploads(
                            uploaded_files=[uploaded],
                            exam_id=eff_exam_id,
                            template_id=str(eff_tpl_id),
                            dpi=eff_dpi,
                            request_user=request_user,
                            source_label="hotfolder_daemon",
                        )
                    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                    done_dst = self._safe_move(proc_path, self.done / day_tag)

                    summary = batch_res.get("summary") or {}
                    rec = {
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                        "filename": proc_path.name,
                        "sha256": file_hash[:16],
                        "status": "completed",
                        "exam_id": eff_exam_id,
                        "template_id": eff_tpl_id,
                        "sheets_processed": int(summary.get("total_processed", len(batch_res.get("results", [])))),
                        "needs_review": int(summary.get("needs_review_count", 0)),
                        "errors_count": len(batch_res.get("errors", [])),
                        "elapsed_ms": elapsed_ms,
                        "archived_to": str(done_dst),
                    }
                    ledger[file_hash] = {
                        "filename": proc_path.name,
                        "processed_at": rec["timestamp"],
                        "sheets_processed": rec["sheets_processed"],
                        "exam_id": eff_exam_id,
                    }
                    self._save_hashes(ledger)
                    self._append_history(rec)
                    processed_records.append(rec)
                    logger.info(
                        "HotFolder processed %s -> %d sheets in %.1f ms",
                        proc_path.name, rec["sheets_processed"], elapsed_ms,
                    )
                except Exception as exc:
                    err_dst = self._safe_move(proc_path, self.failed / day_tag)
                    sidecar = err_dst.with_suffix(err_dst.suffix + ".error.json")
                    err_payload = {
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                        "filename": proc_path.name,
                        "sha256": file_hash[:16],
                        "status": "failed",
                        "error": str(exc),
                        "quarantined_to": str(err_dst),
                    }
                    sidecar.write_text(json.dumps(err_payload, indent=2, ensure_ascii=False), encoding="utf-8")
                    self._append_history(err_payload)
                    failed_records.append(err_payload)
                    logger.exception("HotFolder failed processing %s", proc_path.name)

            return {
                "status": "ok",
                "files_found": len(candidates),
                "processed": processed_records,
                "duplicates": duplicate_records,
                "failed": failed_records,
            }
        finally:
            _HOTFOLDER_LOCK.release()

    # ── Live Status Inspection ───────────────────────────────────────────────

    def get_status(self, recent_limit: int = 20) -> Dict[str, Any]:
        def _count_files(folder: Path) -> int:
            if not folder.exists():
                return 0
            return sum(
                1 for p in folder.rglob("*")
                if p.is_file() and not p.name.endswith(".error.json") and not p.name.startswith(".")
            )

        inbox_files = sorted(
            [
                str(p.relative_to(self.inbox))
                for p in self.inbox.rglob("*")
                if p.is_file()
                and not any(part.startswith(".") for part in p.relative_to(self.inbox).parts)
                and p.suffix.lower() in SUPPORTED_EXTENSIONS
            ]
        ) if self.inbox.exists() else []

        recent: List[Dict[str, Any]] = []
        if self.history_file.exists():
            try:
                lines = self.history_file.read_text(encoding="utf-8").splitlines()
                for ln in reversed(lines[-recent_limit:]):
                    if ln.strip():
                        recent.append(json.loads(ln))
            except Exception:
                pass

        ledger = self._load_hashes()
        return {
            "watch_dir": str(self.root),
            "inbox_dir": str(self.inbox),
            "config": self.load_config(),
            "counts": {
                "inbox": len(inbox_files),
                "processing": _count_files(self.processing),
                "done": _count_files(self.done),
                "failed": _count_files(self.failed),
                "unique_hashes_processed": len(ledger),
            },
            "inbox_preview": inbox_files[:20],
            "recent_history": recent,
        }
