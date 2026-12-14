"""
remark_auditor.py — Remark Office OMR Parallel-Run Diff Auditor
===============================================================
Compares Remark Office OMR exports (CSV / TSV / Excel .xlsx) student-by-student
and question-by-question against our system's PostgreSQL OMR grading results
(or against a second exported file for offline benchmarking).

Designed for Ministry of Education Control Committees to verify 99.9%+ parity
with photographic proof links for every single disputed bubble before retiring Remark.
"""

from __future__ import annotations

import csv
import io
import re
from typing import Any, Dict, List, Optional, Tuple

from omr.providers.opencv_omr import normalize_choice


SEAT_HEADER_ALIASES = {
    "seat", "seat_number", "seatnumber", "seat_no", "seatno",
    "student_id", "studentid", "id", "barcode", "secret_code", "secret",
    "رقم الجلوس", "الجلوس", "رقم الطالب", "الباركود", "الرقم السري",
}

SCORE_HEADER_ALIASES = {
    "score", "total", "total_score", "totalscore", "grade", "marks", "mark",
    "الدرجة", "الدرجة الكلية", "المجموع", "النتيجة",
}

NAME_HEADER_ALIASES = {
    "name", "student_name", "studentname", "الاسم", "اسم الطالب",
}

QUESTION_COL_RE = re.compile(r"^(?:q|question|س|سؤال)?[\s_\-:\.#]*(\d{1,3})$", re.IGNORECASE)


def _clean_cell(val: Any) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    if s.endswith(".0") and s[:-2].isdigit():
        s = s[:-2]
    if s.lower() in ("none", "nan", "null", "blank", "empty", "-", "—", "فارغ", "لم يجب"):
        return ""
    return s


def _norm_answer(val: Any) -> str:
    c = _clean_cell(val)
    if not c:
        return ""
    return normalize_choice(c)


def _extract_question_num(header: str) -> Optional[int]:
    h = str(header or "").strip()
    if not h or h.lower() in SEAT_HEADER_ALIASES or h.lower() in SCORE_HEADER_ALIASES or h.lower() in NAME_HEADER_ALIASES:
        return None
    m = QUESTION_COL_RE.match(h)
    if m:
        q = int(m.group(1))
        if 1 <= q <= 250:
            return q
    return None


def parse_tabular_omr_file(raw_bytes: bytes, filename: str = "remark.csv") -> Dict[str, Any]:
    """
    Parse a Remark Office OMR CSV / TSV / XLSX export into normalized student records:
      {
        "students": {
          "<seat_number>": {
            "seat_number": str,
            "name": str,
            "score": float | None,
            "answers_raw": {1: "T", ...},
            "answers_norm": {1: "A", ...},
          }
        },
        "question_numbers": [1, 2, ..., 50],
        "detected_columns": {...}
      }
    """
    fname = (filename or "").lower()
    rows: List[List[Any]] = []

    if fname.endswith(".xlsx") or fname.endswith(".xlsm"):
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), data_only=True, read_only=True)
        ws = wb.active
        for r in ws.iter_rows(values_only=True):
            if any(v is not None and str(v).strip() != "" for v in r):
                rows.append(list(r))
        wb.close()
    else:
        text = None
        for enc in ("utf-8-sig", "utf-8", "cp1256", "latin-1"):
            try:
                text = raw_bytes.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            raise ValueError("تعذر فك ترميز ملف Remark. يرجى حفظه بصيغة UTF-8 CSV أو Excel (.xlsx).")

        sample = text[:4096]
        delim = "\t" if sample.count("\t") > sample.count(",") else (";" if sample.count(";") > sample.count(",") else ",")
        reader = csv.reader(io.StringIO(text), delimiter=delim)
        for r in reader:
            if any(str(v).strip() != "" for v in r):
                rows.append(r)

    if len(rows) < 2:
        raise ValueError("الملف فارغ أو لا يحتوي على صف عناوين وبيانات طلاب.")

    headers = [str(h or "").strip() for h in rows[0]]
    seat_idx: Optional[int] = None
    score_idx: Optional[int] = None
    name_idx: Optional[int] = None
    q_cols: Dict[int, int] = {}

    for idx, h in enumerate(headers):
        hl = h.lower().strip()
        if seat_idx is None and (hl in SEAT_HEADER_ALIASES or "seat" in hl or "جلوس" in hl):
            seat_idx = idx
            continue
        if score_idx is None and (hl in SCORE_HEADER_ALIASES or "score" in hl or "الدرج" in hl):
            score_idx = idx
            continue
        if name_idx is None and (hl in NAME_HEADER_ALIASES or "اسم" in hl):
            name_idx = idx
            continue
        qnum = _extract_question_num(h)
        if qnum is not None and qnum not in q_cols:
            q_cols[qnum] = idx

    if seat_idx is None:
        # Fallback: first non-question column
        for idx in range(len(headers)):
            if idx not in q_cols.values():
                seat_idx = idx
                break
    if seat_idx is None:
        raise ValueError("تعذر تحديد عمود رقم الجلوس (Seat Number) في ملف Remark.")

    students: Dict[str, Dict[str, Any]] = {}
    for row in rows[1:]:
        if seat_idx >= len(row):
            continue
        seat = _clean_cell(row[seat_idx])
        if not seat:
            continue
        score_val = None
        if score_idx is not None and score_idx < len(row):
            raw_sc = _clean_cell(row[score_idx])
            try:
                score_val = float(raw_sc) if raw_sc != "" else None
            except ValueError:
                score_val = None

        name_val = _clean_cell(row[name_idx]) if (name_idx is not None and name_idx < len(row)) else ""
        ans_raw: Dict[int, str] = {}
        ans_norm: Dict[int, str] = {}
        for qnum, cidx in sorted(q_cols.items()):
            rv = _clean_cell(row[cidx]) if cidx < len(row) else ""
            ans_raw[qnum] = rv
            ans_norm[qnum] = _norm_answer(rv)

        students[seat] = {
            "seat_number": seat,
            "name": name_val,
            "score": score_val,
            "answers_raw": ans_raw,
            "answers_norm": ans_norm,
        }

    return {
        "students": students,
        "question_numbers": sorted(q_cols.keys()),
        "detected_columns": {
            "seat_column": headers[seat_idx],
            "score_column": headers[score_idx] if score_idx is not None else None,
            "name_column": headers[name_idx] if name_idx is not None else None,
            "question_columns_count": len(q_cols),
        },
    }


def load_system_exam_records(exam_id: int) -> Dict[str, Dict[str, Any]]:
    """
    Load our system's graded Submission + OMRSheetResult + OMRQuestionResult records
    for a given exam_id, keyed by seat_number.
    """
    from submissions.models.Submission import Submission
    from omr.models.OMRSheetResult import OMRSheetResult

    records: Dict[str, Dict[str, Any]] = {}
    subs = (
        Submission.objects.filter(exam_id=exam_id, is_deleted=False)
        .select_related("registration")
        .order_by("id")
    )

    for sub in subs:
        lr = sub.layout_result or {}
        seat = _clean_cell(
            (sub.registration.seatNumber if getattr(sub, "registration", None) else "")
            or lr.get("seat_number")
            or lr.get("barcode")
        )
        if not seat:
            continue

        ans_raw: Dict[int, str] = {}
        ans_norm: Dict[int, str] = {}
        q_meta: Dict[int, Dict[str, Any]] = {}

        sheet = OMRSheetResult.objects.filter(submission=sub).prefetch_related("question_results").order_by("-id").first()
        if sheet is not None:
            for qr in sheet.question_results.all():
                qn = int(qr.question_number)
                choice = _clean_cell(qr.final_marked_choice or qr.marked_choice)
                ans_raw[qn] = choice
                ans_norm[qn] = _norm_answer(choice)
                q_meta[qn] = {
                    "confidence_pct": round(float(qr.final_confidence or 0.0) * 100.0, 1),
                    "needs_review": bool(qr.needs_review),
                    "bubble_state": str(qr.bubble_state or ""),
                }
        elif isinstance(sub.omr_result, list):
            for qitem in sub.omr_result:
                qn = int(qitem.get("question_id") or qitem.get("q") or 0)
                if qn <= 0:
                    continue
                choice = _clean_cell(qitem.get("final_marked_choice") or qitem.get("marked_choice"))
                ans_raw[qn] = choice
                ans_norm[qn] = _norm_answer(choice)
                q_meta[qn] = {
                    "confidence_pct": round(float(qitem.get("final_confidence") or 0.0) * 100.0, 1),
                    "needs_review": bool(qitem.get("needs_review", False)),
                    "bubble_state": str(qitem.get("bubble_state") or ""),
                }

        records[seat] = {
            "seat_number": seat,
            "name": _clean_cell(lr.get("student_name") or ""),
            "score": float(sub.total_score) if sub.total_score is not None else None,
            "submission_id": sub.id,
            "annotated_url": f"/api/omr/annotated/{sub.id}/",
            "status": str(sub.status or ""),
            "admin_flags": list(lr.get("admin_flags") or []),
            "answers_raw": ans_raw,
            "answers_norm": ans_norm,
            "q_meta": q_meta,
        }

    return records


def compare_remark_vs_system(
    remark_parsed: Dict[str, Any],
    system_records: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Execute cell-by-cell and score-by-score diff audit between Remark Office OMR and our system.
    """
    rem_students = remark_parsed["students"]
    rem_seats = set(rem_students.keys())
    sys_seats = set(system_records.keys())

    matched_seats = sorted(rem_seats & sys_seats)
    only_in_remark = sorted(rem_seats - sys_seats)
    only_in_system = sorted(sys_seats - rem_seats)

    total_cells = 0
    exact_cells = 0
    exact_students = 0
    score_compared = 0
    score_exact = 0
    max_score_diff = 0.0

    mismatches: List[Dict[str, Any]] = []
    score_mismatches: List[Dict[str, Any]] = []

    for seat in matched_seats:
        r_rec = rem_students[seat]
        s_rec = system_records[seat]

        all_qs = sorted(set(r_rec["answers_norm"].keys()) | set(s_rec["answers_norm"].keys()))
        student_had_diff = False

        for qn in all_qs:
            r_norm = r_rec["answers_norm"].get(qn, "")
            s_norm = s_rec["answers_norm"].get(qn, "")
            total_cells += 1
            if r_norm == s_norm:
                exact_cells += 1
            else:
                student_had_diff = True
                qm = (s_rec.get("q_meta") or {}).get(qn, {})
                mismatches.append({
                    "seat_number": seat,
                    "student_name": s_rec.get("name") or r_rec.get("name") or "",
                    "question_number": qn,
                    "remark_raw": r_rec["answers_raw"].get(qn, "") or "فارغ",
                    "remark_norm": r_norm or "فارغ",
                    "system_raw": s_rec["answers_raw"].get(qn, "") or "فارغ",
                    "system_norm": s_norm or "فارغ",
                    "system_confidence_pct": qm.get("confidence_pct", 0.0),
                    "system_needs_review": bool(qm.get("needs_review", False)),
                    "system_bubble_state": qm.get("bubble_state", ""),
                    "submission_id": s_rec.get("submission_id"),
                    "annotated_url": s_rec.get("annotated_url", ""),
                })

        if not student_had_diff:
            exact_students += 1

        if r_rec.get("score") is not None and s_rec.get("score") is not None:
            score_compared += 1
            diff = abs(float(r_rec["score"]) - float(s_rec["score"]))
            max_score_diff = max(max_score_diff, diff)
            if diff <= 0.01:
                score_exact += 1
            else:
                score_mismatches.append({
                    "seat_number": seat,
                    "student_name": s_rec.get("name") or r_rec.get("name") or "",
                    "remark_score": float(r_rec["score"]),
                    "system_score": float(s_rec["score"]),
                    "diff": round(float(s_rec["score"]) - float(r_rec["score"]), 2),
                    "submission_id": s_rec.get("submission_id"),
                    "annotated_url": s_rec.get("annotated_url", ""),
                })

    cell_acc = round((exact_cells / float(total_cells)) * 100.0, 3) if total_cells else 0.0
    student_acc = round((exact_students / float(len(matched_seats))) * 100.0, 2) if matched_seats else 0.0
    score_acc = round((score_exact / float(score_compared)) * 100.0, 2) if score_compared else None

    return {
        "detected_columns": remark_parsed["detected_columns"],
        "summary": {
            "remark_students": len(rem_seats),
            "system_students": len(sys_seats),
            "matched_students": len(matched_seats),
            "only_in_remark_count": len(only_in_remark),
            "only_in_system_count": len(only_in_system),
            "exact_student_match_count": exact_students,
            "exact_student_match_pct": student_acc,
            "total_cells_compared": total_cells,
            "exact_cell_matches": exact_cells,
            "cell_mismatch_count": len(mismatches),
            "cell_accuracy_pct": cell_acc,
            "score_compared_count": score_compared,
            "score_exact_match_pct": score_acc,
            "max_score_diff": round(max_score_diff, 2),
        },
        "mismatches": mismatches[:500],
        "mismatches_truncated": len(mismatches) > 500,
        "score_mismatches": score_mismatches[:200],
        "only_in_remark": only_in_remark[:200],
        "only_in_system": only_in_system[:200],
    }
