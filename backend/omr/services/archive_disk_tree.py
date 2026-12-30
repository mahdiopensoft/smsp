"""Real on-disk archive tree inspector (lazy single-level + full tree) with Arabic labels."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from academic.models.schools.ExamCenter import ExamCenter
from exams.models.Exam import Exam
from omr.services.archive_path_service import resolve_exam_archive_root, to_relative_archive_path

STATIC_LABELS = {
    "_quarantine": "صندوق العزل (أوراق بمشكلات)",
    "_raw_batches": "النسخ الأصلية الخام (للتدقيق)",
    "raw": "صور أوراق الطلاب السليمة",
    "aligned": "نسخ مصحّحة الميلان",
    "blank_page": "صفحات بيضاء فارغة",
    "unreadable_qr": "QR / باركود غير مقروء",
    "wrong_exam": "اختبار / مادة أخرى",
    "wrong_envelope": "مظروف / مركز آخر",
    "duplicate_file": "ملفات مكررة (SHA-256)",
    "duplicate_seat": "أرقام جلوس مكررة",
    "unknown_seat": "أرقام جلوس غير مسجلة",
    "corrupt_file": "ملفات تالفة",
    "manifest.json": "فهرس المظروف",
}


def _build_labeler() -> Any:
    from OpenSoftCoreV41.common.models.Directorate import Directorate
    from OpenSoftCoreV41.common.models.Governorate import Governorate

    gov_names = dict(Governorate.objects.values_list("id", "name_ar"))
    dir_names = dict(Directorate.objects.values_list("id", "name_ar"))
    ctr_names = dict(ExamCenter.objects.values_list("id", "name_ar"))

    def _label_for(name: str) -> str:
        if name in STATIC_LABELS:
            return STATIC_LABELS[name]
        if name.startswith("gov_") and name[4:].isdigit():
            return f"محافظة: {gov_names.get(int(name[4:]), name[4:])}"
        if name.startswith("dir_") and name[4:].isdigit():
            return f"مديرية: {dir_names.get(int(name[4:]), name[4:])}"
        if name.startswith("ctr_"):
            part = name.split("_", 2)[1] if len(name.split("_", 2)) >= 2 else ""
            if part.isdigit() and int(part) in ctr_names:
                return ctr_names[int(part)]
        if name.startswith("env_"):
            return f"مظروف {name[4:]}"
        if name.startswith("batch_") and name[6:].isdigit():
            return f"دفعة رفع #{name[6:]}"
        return ""

    return _label_for


def _fast_dir_stats(path: Path) -> tuple[int, int, int]:
    """Return (files_inside, total_bytes, direct_children_count) using fast os.scandir."""
    files_cnt = 0
    total_bytes = 0
    direct_cnt = 0
    stack = [path]
    is_root = True
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for entry in it:
                    if is_root:
                        direct_cnt += 1
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(Path(entry.path))
                    elif entry.is_file(follow_symlinks=False):
                        files_cnt += 1
                        total_bytes += entry.stat(follow_symlinks=False).st_size
        except OSError:
            continue
        is_root = False
    return files_cnt, total_bytes, direct_cnt


def inspect_disk_children(exam: Exam, parent_key: str = "") -> dict[str, Any]:
    """Fast lazy single-level disk listing (instant expand like /organizations)."""
    root = resolve_exam_archive_root(exam).resolve()
    rel_clean = (parent_key or "").strip().strip("/")
    target = (root / rel_clean).resolve() if rel_clean else root
    try:
        target.relative_to(root)
    except ValueError:
        return {"success": False, "message": "مسار غير صالح."}

    if not root.exists():
        return {
            "success": True,
            "mode": "real",
            "lazy": True,
            "parent_key": rel_clean,
            "root_path": str(root),
            "relative_root": to_relative_archive_path(root),
            "exists": False,
            "nodes": [],
            "summary": {"folders": 0, "files": 0, "total_mb": 0},
        }
    if not target.is_dir():
        return {"success": False, "message": "المجلد غير موجود."}

    label_for = _build_labeler()
    depth = 0 if not rel_clean else rel_clean.count("/") + 1
    entries = sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name))
    nodes: list[dict[str, Any]] = []
    for entry in entries:
        key = str(entry.relative_to(root))
        if entry.is_dir():
            cf, cb, direct = _fast_dir_stats(entry)
            nodes.append({
                "key": key, "parent_key": rel_clean, "type": "dir",
                "name": entry.name, "label_ar": label_for(entry.name),
                "depth": depth, "size_kb": round(cb / 1024.0, 1),
                "files_inside": cf, "has_children": direct > 0, "direct_count": direct,
            })
        else:
            sz = entry.stat().st_size
            nodes.append({
                "key": key, "parent_key": rel_clean, "type": "file",
                "name": entry.name, "label_ar": label_for(entry.name),
                "depth": depth, "size_kb": round(sz / 1024.0, 1),
                "files_inside": 0, "has_children": False, "direct_count": 0,
            })

    summary = {"folders": 0, "files": 0, "total_mb": 0}
    if not rel_clean:
        dir_count = 0
        file_count = 0
        total_bytes = 0
        for _, dirs, files in os.walk(root):
            dir_count += len(dirs)
            file_count += len(files)
        for n in nodes:
            if n["type"] == "dir":
                total_bytes += int((n["size_kb"] or 0) * 1024)
            else:
                total_bytes += int((n["size_kb"] or 0) * 1024)
        summary = {
            "folders": dir_count,
            "files": file_count,
            "total_mb": round(total_bytes / (1024.0 * 1024.0), 2),
        }

    return {
        "success": True,
        "mode": "real",
        "lazy": True,
        "parent_key": rel_clean,
        "root_path": str(root),
        "relative_root": to_relative_archive_path(root),
        "exists": True,
        "count": len(nodes),
        "summary": summary,
        "nodes": nodes,
    }


def inspect_disk_tree(exam: Exam, max_depth: int = 7) -> dict[str, Any]:
    """Return full real on-disk directory & file tree for `exam` (used for search / expand all)."""
    root = resolve_exam_archive_root(exam)
    if not root.exists():
        return {
            "success": True,
            "mode": "real",
            "root_path": str(root),
            "relative_root": to_relative_archive_path(root),
            "exists": False,
            "nodes": [],
            "summary": {"folders": 0, "files": 0, "total_mb": 0},
        }

    label_for = _build_labeler()
    nodes: list[dict[str, Any]] = []
    dir_count = 0
    file_count = 0
    total_bytes = 0

    def _walk(path: Path, depth: int, parent_key: str) -> tuple[int, int]:
        nonlocal dir_count, file_count, total_bytes
        if depth > max_depth or len(nodes) >= 400:
            return 0, 0
        sub_files = 0
        sub_bytes = 0
        entries = sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name))
        for entry in entries:
            if len(nodes) >= 400:
                break
            rel_key = str(entry.relative_to(root))
            if entry.is_dir():
                dir_count += 1
                idx = len(nodes)
                nodes.append({
                    "key": rel_key, "parent_key": parent_key, "type": "dir",
                    "name": entry.name, "label_ar": label_for(entry.name),
                    "depth": depth, "size_kb": None, "files_inside": 0, "has_children": True,
                })
                cf, cb = _walk(entry, depth + 1, rel_key)
                nodes[idx]["files_inside"] = cf
                nodes[idx]["size_kb"] = round(cb / 1024.0, 1)
                sub_files += cf
                sub_bytes += cb
            else:
                sz = entry.stat().st_size
                file_count += 1
                total_bytes += sz
                sub_files += 1
                sub_bytes += sz
                nodes.append({
                    "key": rel_key, "parent_key": parent_key, "type": "file",
                    "name": entry.name, "label_ar": label_for(entry.name),
                    "depth": depth, "size_kb": round(sz / 1024.0, 1), "files_inside": 0, "has_children": False,
                })
        return sub_files, sub_bytes

    _walk(root, 0, "")
    return {
        "success": True,
        "mode": "real",
        "root_path": str(root),
        "relative_root": to_relative_archive_path(root),
        "exists": True,
        "count": len(nodes),
        "summary": {
            "folders": dir_count,
            "files": file_count,
            "total_mb": round(total_bytes / (1024.0 * 1024.0), 2),
        },
        "nodes": nodes,
    }


def build_blueprint_disk_tree(exam: Exam) -> dict[str, Any]:
    """Build an illustrative full-hierarchy blueprint using REAL DB exam entities (zero N+1 queries)."""
    from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
    from exams.models.StudentExamRegistration import StudentExamRegistration
    from omr.services.envelope_lookup_service import resolve_envelope_centers

    root = resolve_exam_archive_root(exam)
    envelopes = list(
        ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False)
        .select_related("exam_center", "exam_center__governorate", "exam_center__directorate", "governorate", "directorate")
        .order_by("global_sequence", "envelope_number", "id")
    )
    env_ids = [e.id for e in envelopes]
    resolved_map = resolve_envelope_centers([e.id for e in envelopes if not e.exam_center_id])
    ctr_objs = {
        c.id: c
        for c in ExamCenter.objects.filter(id__in={v[0] for v in resolved_map.values() if v and v[0]}).select_related(
            "governorate", "directorate"
        )
    }

    # Single query for sample seat numbers (eliminates N+1!)
    sample_seats_map: dict[int, list[str]] = {}
    for eid, seat in (
        StudentExamRegistration.objects.filter(envelope_id__in=env_ids, is_deleted=False)
        .order_by("envelope_id", "seatNumber")
        .values_list("envelope_id", "seatNumber")
    ):
        bucket = sample_seats_map.setdefault(eid, [])
        if len(bucket) < 2 and seat:
            bucket.append(str(seat))

    tree: dict[tuple[int, str], dict[tuple[int, str], dict[tuple[int, str, str], list[ExamPrintEnvelope]]]] = {}
    for env in envelopes:
        rc = resolved_map.get(env.id)
        ctr = env.exam_center or (ctr_objs.get(rc[0]) if rc else None)
        g_id = (ctr.governorate_id if ctr else None) or env.governorate_id or exam.governorate_id or 0
        g_name = (ctr.governorate.name_ar if (ctr and ctr.governorate) else None) or (env.governorate.name_ar if env.governorate else "غير محددة")
        d_id = (ctr.directorate_id if ctr else None) or env.directorate_id or exam.directorate_id or 0
        d_name = (ctr.directorate.name_ar if (ctr and ctr.directorate) else None) or (env.directorate.name_ar if env.directorate else "غير محددة")
        c_key = (ctr.id if ctr else 0, (ctr.code if ctr else "") or "ctr", ctr.name_ar if ctr else "مركز غير محدد")
        tree.setdefault((g_id, g_name), {}).setdefault((d_id, d_name), {}).setdefault(c_key, []).append(env)

    nodes: list[dict[str, Any]] = []
    dir_count = 0
    file_count = 0

    def _add_dir(key: str, parent: str, name: str, label: str, depth: int, files_inside: int) -> None:
        nonlocal dir_count
        dir_count += 1
        nodes.append({"key": key, "parent_key": parent, "type": "dir", "name": name, "label_ar": label, "depth": depth, "size_kb": None, "files_inside": files_inside, "has_children": files_inside > 0})

    def _add_file(key: str, parent: str, name: str, label: str, depth: int) -> None:
        nonlocal file_count
        file_count += 1
        nodes.append({"key": key, "parent_key": parent, "type": "file", "name": name, "label_ar": label, "depth": depth, "size_kb": None, "files_inside": 0, "has_children": False})

    year_obj = getattr(exam, "year", None)
    year_seg = root.parent.name
    year_label = f"السنة الدراسية: {year_obj.hijri_year}هـ" if (year_obj and getattr(year_obj, "hijri_year", None)) else (f"السنة الدراسية: {year_seg}" if year_seg != "no_year" else "بدون سنة دراسية")
    if year_obj and getattr(year_obj, "gregorian_year", None):
        year_label = f"{year_label} - {year_obj.gregorian_year}م"
    subj_obj = getattr(exam, "school_subject", None) or getattr(exam, "subject", None)
    subj_name = getattr(subj_obj, "name_ar", "") or ""
    exam_label = f"{exam.title} — {subj_name}" if subj_name else exam.title
    grand_total = sum(int(e.students_count or 0) + 1 for dirs in tree.values() for ctrs in dirs.values() for envs in ctrs.values() for e in envs)
    year_key, exam_key = year_seg, f"{year_seg}/{root.name}"
    _add_dir(year_key, "", year_seg, year_label, 0, grand_total)
    _add_dir(exam_key, year_key, root.name, exam_label, 1, grand_total)

    for (g_id, g_name), dirs in sorted(tree.items()):
        g_name_fs = f"gov_{g_id}"
        g_key = f"{exam_key}/{g_name_fs}"
        g_total = sum(int(e.students_count or 0) + 1 for d in dirs.values() for c in d.values() for e in c)
        _add_dir(g_key, exam_key, g_name_fs, f"محافظة: {g_name}", 2, g_total)
        for (d_id, d_name), ctrs in sorted(dirs.items()):
            d_key = f"{g_key}/dir_{d_id}"
            d_total = sum(int(e.students_count or 0) + 1 for c in ctrs.values() for e in c)
            _add_dir(d_key, g_key, f"dir_{d_id}", f"مديرية: {d_name}", 3, d_total)
            for (c_id, c_code, c_name), envs in sorted(ctrs.items()):
                c_name_fs = f"ctr_{c_id}_{c_code}"
                c_key = f"{d_key}/{c_name_fs}"
                c_total = sum(int(e.students_count or 0) + 1 for e in envs)
                _add_dir(c_key, d_key, c_name_fs, c_name, 4, c_total)
                for env in envs:
                    e_name_fs = f"env_{env.envelope_code}"
                    e_key = f"{c_key}/{e_name_fs}"
                    cnt = int(env.students_count or 0)
                    _add_dir(e_key, c_key, e_name_fs, f"مظروف {env.envelope_code}", 5, cnt + 1)
                    raw_key = f"{e_key}/raw"
                    _add_dir(raw_key, e_key, "raw", f"صور أوراق الطلاب السليمة ({cnt} ورقة)", 6, cnt)
                    sample_seats = sample_seats_map.get(env.id, [])
                    for seat in sample_seats:
                        _add_file(f"{raw_key}/seat_{seat}.jpg", raw_key, f"seat_{seat}.jpg", f"ورقة الطالب {seat}", 7)
                    if cnt > len(sample_seats):
                        _add_file(f"{raw_key}/...", raw_key, f"... (+{cnt - len(sample_seats)} ورقة)", "بقية أوراق المظروف", 7)
                    _add_file(f"{e_key}/manifest.json", e_key, "manifest.json", "فهرس المظروف الرسمي", 6)

    raw_batches_key = f"{exam_key}/_raw_batches"
    quarantine_key = f"{exam_key}/_quarantine"
    _add_dir(raw_batches_key, exam_key, "_raw_batches", "النسخ الأصلية الخام (للتدقيق)", 2, 0)
    _add_dir(quarantine_key, exam_key, "_quarantine", "صندوق العزل (أوراق بمشكلات)", 2, 0)
    for rk in ("blank_page", "unreadable_qr", "duplicate_file", "duplicate_seat", "wrong_exam", "wrong_envelope"):
        _add_dir(f"{quarantine_key}/{rk}", quarantine_key, rk, STATIC_LABELS[rk], 3, 0)

    return {
        "success": True,
        "mode": "blueprint",
        "root_path": str(root),
        "relative_root": to_relative_archive_path(root),
        "exists": True,
        "count": len(nodes),
        "summary": {"folders": dir_count, "files": file_count, "total_mb": None},
        "nodes": nodes,
    }
