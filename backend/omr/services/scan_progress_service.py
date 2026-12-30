"""Real-time server-side progress tracker for scan-only archiving (`scan_archive`).

Reuses the existing IPC/Redis transport from `omr.services.batch.progress` so polling
through `GET /api/omr/batch-progress/<token>/` works seamlessly with zero fake timers.
"""

from __future__ import annotations

import threading
import time
from typing import Any

from django.db.models import Count

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.services.batch.progress import _write_progress, sanitize_token
from omr.services.envelope_lookup_service import resolve_envelope_centers
from submissions.models.Submission import Submission

PHASE_ORDER = ("saving_raw", "extracting_qr", "checking_duplicates", "archiving", "done")
PHASE_LABELS_AR = {
    "saving_raw": "حفظ النسخة الأصلية على السيرفر",
    "extracting_qr": "استخراج الصفحات وقراءة الـ QR بالتوازي",
    "checking_duplicates": "فحص المكرر والمظاريف المقفلة",
    "archiving": "فرز الأوراق وبناء هيكل المجلدات",
    "needs_confirmation": "بانتظار قرارك حول المظاريف المكررة",
    "done": "اكتملت الأرشفة",
}
_LOCKED_ENV_STATUSES = {"grading", "graded", "grading_approved", "review_approved"}


class ScanProgressTracker:
    """Thread-safe progress & live archive-tree publisher (no-op when token is empty)."""

    def __init__(self, token: str | None, *, user_id: int | None = None, exam: Exam | None = None):
        self.token = sanitize_token(token)
        self._lock = threading.Lock()
        self._env_nodes: dict[int, dict[str, Any]] = {}
        self._state: dict[str, Any] = {
            "kind": "scan_archive",
            "token": self.token,
            "user_id": user_id,
            "status": "running",
            "phase": "saving_raw",
            "stage": "extract",
            "stage_label": PHASE_LABELS_AR["saving_raw"],
            "phase_index": 0,
            "stage_index": 0,
            "batch_id": None,
            "total_files": 0,
            "total_sheets": 0,
            "done_sheets": 0,
            "archived_count": 0,
            "quarantined_count": 0,
            "skipped_count": 0,
            "blank_count": 0,
            "cover_count": 0,
            "qr_ok": 0,
            "qr_fail": 0,
            "workers": 0,
            "percent": 0.0,
            "started_at": time.time(),
            "updated_at": time.time(),
            "finished_at": None,
            "elapsed_ms": 0.0,
            "sheets_per_sec": 0.0,
            "message": "",
            "duplicate_info": None,
            "live_tree": [],
            "result": None,
        }
        if exam is not None and self.enabled:
            self._init_tree(exam)
        self._publish()

    @property
    def enabled(self) -> bool:
        return self.token is not None

    def _init_tree(self, exam: Exam) -> None:
        envs = list(
            ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False)
            .select_related("exam_center", "exam_center__directorate", "exam_center__directorate__fk_governorate", "organization")
            .order_by("global_sequence", "envelope_number", "id")
        )
        missing_cids = [e.id for e in envs if not e.exam_center_id]
        fallback_ctrs = resolve_envelope_centers(missing_cids) if missing_cids else {}
        archived_map = dict(
            Submission.objects.filter(exam=exam, is_deleted=False, envelope_id__isnull=False)
            .values("envelope_id")
            .annotate(c=Count("id"))
            .values_list("envelope_id", "c")
        )
        for env in envs:
            ctr = env.exam_center
            cname = ctr.name_ar if ctr else (fallback_ctrs.get(env.id, (None, "", ""))[1] or "مركز غير محدد")
            cid = env.exam_center_id or (fallback_ctrs.get(env.id, (0, "", ""))[0] or 0)
            dname = ctr.directorate.name_ar if (ctr and ctr.directorate) else "عام"
            gname = ctr.directorate.fk_governorate.name_ar if (ctr and ctr.directorate and ctr.directorate.fk_governorate) else "عام"
            expected = int(env.received_sheets_count) if env.received_sheets_count is not None else int(env.students_count or 0)
            self._env_nodes[int(env.id)] = {
                "envelope_id": int(env.id),
                "envelope_code": env.envelope_code,
                "gov_name": gname,
                "dir_name": dname,
                "center_id": int(cid),
                "center_name": cname,
                "school_name": env.organization.name_ar if env.organization else "",
                "expected_sheets": expected,
                "archived_before": int(archived_map.get(env.id, 0)),
                "archived_now": 0,
                "skipped_now": 0,
                "quarantined_now": 0,
                "is_locked": env.status in _LOCKED_ENV_STATUSES,
                "status": "locked" if env.status in _LOCKED_ENV_STATUSES else "waiting",
                "env_status": env.status,
            }

    def _build_grouped_tree(self) -> list[dict[str, Any]]:
        """Return compact nested hierarchy for touched/active envelopes first (fast payload)."""
        gov_map: dict[str, dict[str, Any]] = {}
        for node in self._env_nodes.values():
            touched = node["archived_now"] > 0 or node["skipped_now"] > 0 or node["quarantined_now"] > 0 or node["status"] in ("sorting", "complete", "locked_skipped", "skipped")
            if not touched:
                continue
            g = gov_map.setdefault(node["gov_name"], {"name": node["gov_name"], "archived_now": 0, "skipped_now": 0, "directorates": {}})
            g["archived_now"] += node["archived_now"]
            g["skipped_now"] += node["skipped_now"]
            d = g["directorates"].setdefault(node["dir_name"], {"name": node["dir_name"], "archived_now": 0, "skipped_now": 0, "centers": {}})
            d["archived_now"] += node["archived_now"]
            d["skipped_now"] += node["skipped_now"]
            c = d["centers"].setdefault(node["center_id"], {"id": node["center_id"], "name": node["center_name"], "archived_now": 0, "skipped_now": 0, "envelopes": []})
            c["archived_now"] += node["archived_now"]
            c["skipped_now"] += node["skipped_now"]
            c["envelopes"].append(
                {
                    "envelope_id": node["envelope_id"],
                    "envelope_code": node["envelope_code"],
                    "school_name": node["school_name"],
                    "expected_sheets": node["expected_sheets"],
                    "archived_total": node["archived_before"] + node["archived_now"],
                    "archived_now": node["archived_now"],
                    "skipped_now": node["skipped_now"],
                    "quarantined_now": node["quarantined_now"],
                    "is_locked": node["is_locked"],
                    "status": node["status"],
                }
            )
        out = []
        for g in gov_map.values():
            dirs = []
            for d in g["directorates"].values():
                dirs.append({**d, "centers": list(d["centers"].values())})
            out.append({**g, "directorates": dirs})
        return out

    def _publish(self) -> None:
        if not self.enabled:
            return
        now = time.time()
        st = self._state
        st["updated_at"] = now
        st["elapsed_ms"] = round((now - st["started_at"]) * 1000.0, 1)
        total = int(st["total_sheets"] or 0)
        done = int(st["done_sheets"] or 0)
        st["percent"] = round(min(100.0, (done / total) * 100.0), 1) if total > 0 else 0.0
        elapsed_s = max(now - st["started_at"], 1e-6)
        st["sheets_per_sec"] = round(done / elapsed_s, 2) if done else 0.0
        st["live_tree"] = self._build_grouped_tree()
        _write_progress(self.token, dict(st))

    def set_phase(self, phase: str, *, message: str = "", **fields: Any) -> None:
        if not self.enabled:
            return
        with self._lock:
            self._state["phase"] = phase
            self._state["stage"] = phase
            self._state["stage_label"] = PHASE_LABELS_AR.get(phase, phase)
            idx = PHASE_ORDER.index(phase) if phase in PHASE_ORDER else 0
            self._state["phase_index"] = idx
            self._state["stage_index"] = idx
            if message:
                self._state["message"] = message
            self._state.update(fields)
            self._publish()

    def update_extraction(self, payload: dict[str, Any]) -> None:
        if not self.enabled:
            return
        with self._lock:
            total = int(payload.get("total") or 0)
            done = int(payload.get("done") or 0)
            self._state["total_sheets"] = total
            self._state["done_sheets"] = done
            self._state["blank_count"] = int(payload.get("blank") or 0)
            self._state["qr_ok"] = int(payload.get("qr_ok") or 0)
            self._state["qr_fail"] = int(payload.get("qr_fail") or 0)
            self._publish()

    def mark_duplicate_envelopes(self, dup_rows: list[dict[str, Any]], *, status_override: str | None = None) -> None:
        if not self.enabled:
            return
        with self._lock:
            for r in dup_rows:
                eid = int(r.get("envelope_id") or 0)
                if eid in self._env_nodes:
                    node = self._env_nodes[eid]
                    node["skipped_now"] = int(r.get("duplicate_count") or 0)
                    node["is_locked"] = bool(r.get("is_locked"))
                    node["status"] = status_override or ("locked_skipped" if node["is_locked"] else "skipped")
            self._publish()

    def record_persist_progress(
        self,
        *,
        done: int,
        total: int,
        archived_count: int,
        quarantined_count: int,
        cover_count: int,
        blank_count: int,
        env_deltas: dict[int, dict[str, int]],
    ) -> None:
        if not self.enabled:
            return
        with self._lock:
            self._state["done_sheets"] = int(done)
            self._state["total_sheets"] = int(total)
            self._state["archived_count"] = int(archived_count)
            self._state["quarantined_count"] = int(quarantined_count)
            self._state["cover_count"] = int(cover_count)
            self._state["blank_count"] = int(blank_count)
            for eid, d in env_deltas.items():
                node = self._env_nodes.get(int(eid))
                if node is None:
                    continue
                node["archived_now"] = int(d.get("archived", 0))
                node["quarantined_now"] = int(d.get("quarantined", 0))
                if node["status"] in ("locked_skipped", "skipped") and node["archived_now"] == 0:
                    continue
                total_arch = node["archived_before"] + node["archived_now"]
                if node["expected_sheets"] > 0 and total_arch >= node["expected_sheets"] and node["quarantined_now"] == 0:
                    node["status"] = "complete"
                else:
                    node["status"] = "sorting"
            self._publish()

    def pause_for_confirmation(self, *, batch_id: int, dup_payload: dict[str, Any], rejected_count: int = 0) -> None:
        if not self.enabled:
            return
        self.mark_duplicate_envelopes(dup_payload.get("duplicate_envelopes") or [])
        with self._lock:
            self._state["status"] = "needs_confirmation"
            self._state["phase"] = "checking_duplicates"
            self._state["stage_label"] = PHASE_LABELS_AR["needs_confirmation"]
            self._state["batch_id"] = batch_id
            self._state["rejected_count"] = int(rejected_count)
            self._state["message"] = dup_payload.get("message") or ""
            self._state["duplicate_info"] = dup_payload
            self._publish()

    def finish(self, *, status: str, message: str = "", result: dict[str, Any] | None = None, batch_id: int | None = None) -> None:
        if not self.enabled:
            return
        with self._lock:
            for node in self._env_nodes.values():
                if node["status"] == "sorting":
                    total_arch = node["archived_before"] + node["archived_now"]
                    node["status"] = "complete" if (node["expected_sheets"] > 0 and total_arch >= node["expected_sheets"]) else "partial"
            self._state["status"] = status
            self._state["phase"] = "done"
            self._state["stage"] = "done"
            self._state["stage_label"] = PHASE_LABELS_AR["done"]
            self._state["phase_index"] = len(PHASE_ORDER)
            self._state["stage_index"] = len(PHASE_ORDER)
            if batch_id is not None:
                self._state["batch_id"] = batch_id
            if message:
                self._state["message"] = message
            if result is not None:
                self._state["result"] = result
                self._state["archived_count"] = int(result.get("archived_count") or 0)
                self._state["quarantined_count"] = int(result.get("quarantined_count") or 0)
                self._state["skipped_count"] = int(result.get("skipped_count") or 0)
                self._state["blank_count"] = int(result.get("blank_count") or 0)
                self._state["cover_count"] = int(result.get("cover_count") or 0)
                self._state["percent"] = 100.0 if status in ("completed", "partially_completed") else self._state["percent"]
            self._state["duplicate_info"] = None
            self._state["finished_at"] = time.time()
            self._publish()
