"""CUDA-free, Django-free multiprocessing worker for high-speed OMR scan pre-decoding.

Runs in an isolated subprocess so Linux `fork` workers execute PyMuPDF (`fitz`), OpenCV,
`zxingcpp`, `pyzbar`, and SHA-256 across CPU cores with zero GIL contention and zero CUDA fork risk.

Usage: python -m omr.services.scan_parallel_worker <spec_json_path> <out_json_path>
"""

from __future__ import annotations

import hashlib
import json
import multiprocessing as mp
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np

cv2.setNumThreads(1)

BACKEND_DIR = str(Path(__file__).resolve().parents[2])
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from omr.services.envelope_barcode_decoder import _decode_pass  # noqa: E402

# Pure regexes duplicated cleanly to avoid importing Django models inside this worker.
_SHEET_QR_RE = re.compile(r"^\s*([A-Za-z0-9]+)\s*P\.\s*([A-Za-z0-9]+)\s*N\s*([A-Za-z0-9-]+)\s*$", re.IGNORECASE)
_SEAT_ONLY_RE = re.compile(r"^\s*(\d{3,16})\s*$")


def _is_blank(gray: np.ndarray, ink_threshold: int = 215, max_ink_ratio: float = 0.0025) -> bool:
    if gray is None or gray.size == 0:
        return True
    h, w = gray.shape[:2]
    my, mx = max(1, int(h * 0.03)), max(1, int(w * 0.03))
    inner = gray[my : h - my, mx : w - mx] if (h > 2 * my and w > 2 * mx) else gray
    return (float(np.count_nonzero(inner < ink_threshold)) / float(inner.size)) < max_ink_ratio and float(np.std(inner)) < 12.0


def _decode_fast(gray: np.ndarray) -> list[str]:
    h, w = gray.shape[:2]
    found: list[str] = []

    def _collect(img_pass: np.ndarray) -> bool:
        for t in _decode_pass(img_pass):
            if t not in found:
                found.append(t)
        return any(_SHEET_QR_RE.match(t) or t.upper().startswith("ENV|") or ("|" in t and len(t.split("|")) == 3) for t in found)

    if max(h, w) > 1500:
        sc = 1400.0 / float(max(h, w))
        if _collect(cv2.resize(gray, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)):
            return found
    if _collect(gray):
        return found
    if max(h, w) < 1100:
        sc = 1500.0 / float(max(1, max(h, w)))
        if _collect(cv2.resize(gray, None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC)):
            return found
    _collect(cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11))
    return found


def _parse_qr(raw_texts: list[str]) -> dict[str, str]:
    cleaned = [t.strip() for t in raw_texts if t and t.strip()]
    if not cleaned:
        return {"raw": "", "exam_code": "", "subject_code": "", "model_code": "", "seat_number": ""}
    for text in cleaned:
        if text.upper().startswith("ENV|"):
            parts = [p.strip() for p in text.split("|") if p.strip()]
            return {"raw": text, "exam_code": "", "subject_code": "", "model_code": "", "seat_number": "", "is_envelope_cover": "1", "envelope_code": parts[1] if len(parts) > 1 else ""}
    for text in cleaned:
        if "|" in text:
            parts = [p.strip() for p in text.split("|") if p.strip()]
            if len(parts) == 3 and re.match(r"^[A-Za-z0-9-]+$", parts[-1]):
                return {"raw": text, "exam_code": parts[0], "subject_code": "", "model_code": parts[1], "seat_number": parts[2]}
    for text in cleaned:
        m = _SHEET_QR_RE.match(text)
        if m:
            return {"raw": text, "exam_code": "", "subject_code": m.group(1), "model_code": m.group(2), "seat_number": m.group(3)}
    for text in cleaned:
        if text.startswith("{") and text.endswith("}"):
            try:
                data = json.loads(text)
            except ValueError:
                data = None
            if isinstance(data, dict):
                seat = str(data.get("seat_number") or data.get("seat") or data.get("seatNumber") or "").strip()
                if seat:
                    return {"raw": text, "exam_code": str(data.get("exam_code") or "").strip(), "subject_code": str(data.get("subject_code") or "").strip(), "model_code": str(data.get("model_code") or "").strip(), "seat_number": seat}
    for text in cleaned:
        m = _SEAT_ONLY_RE.match(text)
        if m:
            return {"raw": text, "exam_code": "", "subject_code": "", "model_code": "", "seat_number": m.group(1)}
    return {"raw": cleaned[0], "exam_code": "", "subject_code": "", "model_code": "", "seat_number": ""}


def _process_image_job(job: dict[str, Any]) -> dict[str, Any]:
    try:
        raw_bytes = Path(job["path"]).read_bytes()
        sha = hashlib.sha256(raw_bytes).hexdigest()
        img = cv2.imdecode(np.frombuffer(raw_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            return {"ok": False, "seq": job["seq"], "name": job["name"], "page_num": job["page_num"], "path": job["path"], "sha": sha, "error": "corrupt"}
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        if _is_blank(gray):
            return {"ok": True, "seq": job["seq"], "name": job["name"], "page_num": job["page_num"], "path": job["path"], "sha": sha, "is_blank": True, "parsed": {}}
        parsed = _parse_qr(_decode_fast(gray))
        return {"ok": True, "seq": job["seq"], "name": job["name"], "page_num": job["page_num"], "path": job["path"], "sha": sha, "is_blank": False, "parsed": parsed}
    except Exception as exc:
        return {"ok": False, "seq": job["seq"], "name": job["name"], "page_num": job["page_num"], "path": job["path"], "sha": "", "error": str(exc)}


def _process_pdf_chunk(args: tuple[str, str, int, list[int], int, str]) -> list[dict[str, Any]]:
    import fitz

    pdf_path, out_dir, dpi, indices, seq_offset, stem = args
    doc = fitz.open(pdf_path)
    out: list[dict[str, Any]] = []
    for idx in indices:
        seq = seq_offset + idx + 1
        name = f"{stem}_page_{idx + 1}.jpg"
        dst = Path(out_dir) / f"pdf_{seq:06d}.jpg"
        try:
            pix = doc[idx].get_pixmap(dpi=dpi, alpha=False)
            arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
            gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
            bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
            ok, buf = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
            if not ok:
                out.append({"ok": False, "seq": seq, "name": name, "page_num": idx + 1, "path": "", "sha": "", "error": "encode_failed"})
                continue
            jb = buf.tobytes()
            sha = hashlib.sha256(jb).hexdigest()
            dst.write_bytes(jb)
            if _is_blank(gray):
                out.append({"ok": True, "seq": seq, "name": name, "page_num": idx + 1, "path": str(dst), "sha": sha, "is_blank": True, "parsed": {}})
                continue
            parsed = _parse_qr(_decode_fast(gray))
            out.append({"ok": True, "seq": seq, "name": name, "page_num": idx + 1, "path": str(dst), "sha": sha, "is_blank": False, "parsed": parsed})
        except Exception as exc:
            out.append({"ok": False, "seq": seq, "name": name, "page_num": idx + 1, "path": "", "sha": "", "error": str(exc)})
    doc.close()
    return out


def _write_progress(progress_path: str | None, data: dict[str, Any]) -> None:
    if not progress_path:
        return
    try:
        tmp = f"{progress_path}.{os.getpid()}.tmp"
        Path(tmp).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, progress_path)
    except OSError:
        pass


def run_spec(spec: dict[str, Any], progress_path: str | None = None) -> dict[str, Any]:
    import fitz

    t0 = time.perf_counter()
    workers = max(2, min(12, int(spec.get("workers") or (os.cpu_count() or 4) // 2)))
    dpi = int(spec.get("dpi") or 220)
    out_dir = spec["out_dir"]
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    ctx = mp.get_context("fork" if hasattr(os, "fork") else "spawn")

    pdf_chunks: list[tuple[str, str, int, list[int], int, str]] = []
    total_pages = 0
    for pdf_job in spec.get("pdfs") or []:
        doc = fitz.open(pdf_job["path"])
        n_pages = len(doc)
        doc.close()
        total_pages += n_pages
        if n_pages == 0:
            continue
        chunk_size = max(4, min(12, (n_pages + workers - 1) // workers))
        for start in range(0, n_pages, chunk_size):
            indices = list(range(start, min(n_pages, start + chunk_size)))
            pdf_chunks.append((pdf_job["path"], out_dir, dpi, indices, pdf_job["seq_offset"], pdf_job["stem"]))

    img_jobs = spec.get("images") or []
    total_pages += len(img_jobs)
    done = 0
    blank = 0
    qr_ok = 0
    qr_fail = 0
    last_emit = 0.0

    def _emit(force: bool = False) -> None:
        nonlocal last_emit
        now = time.perf_counter()
        if not force and (now - last_emit) < 0.2:
            return
        last_emit = now
        _write_progress(
            progress_path,
            {"done": done, "total": total_pages, "blank": blank, "qr_ok": qr_ok, "qr_fail": qr_fail},
        )

    def _tally(item: dict[str, Any]) -> None:
        nonlocal done, blank, qr_ok, qr_fail
        done += 1
        if item.get("is_blank"):
            blank += 1
        elif item.get("ok") and (item.get("parsed") or {}).get("seat_number"):
            qr_ok += 1
        elif item.get("ok"):
            qr_fail += 1

    _emit(force=True)
    results: list[dict[str, Any]] = []
    with ctx.Pool(processes=workers) as pool:
        if pdf_chunks:
            for part in pool.imap_unordered(_process_pdf_chunk, pdf_chunks):
                for item in part:
                    results.append(item)
                    _tally(item)
                _emit()
        if img_jobs:
            for item in pool.imap_unordered(_process_image_job, img_jobs, chunksize=8):
                results.append(item)
                _tally(item)
                _emit()

    _emit(force=True)
    results.sort(key=lambda r: int(r.get("seq") or 0))
    return {"ok": True, "workers": workers, "prep_seconds": round(time.perf_counter() - t0, 3), "results": results}


def main() -> None:
    spec_path, out_path = Path(sys.argv[1]), Path(sys.argv[2])
    progress_path = sys.argv[3] if len(sys.argv) > 3 else None
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    payload = run_spec(spec, progress_path=progress_path)
    out_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
