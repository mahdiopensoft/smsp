"""
Direct LAN & Local OS Printer Transport Layer (`raw_9100` PJL, `ipp` 631, `os_spooler`).
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import http.client
import json
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

_SAFE_PJL_RE = re.compile(r"[^A-Za-z0-9_.\-]+")
_VIRTUAL_PORT_PREFIXES = ("PORTPROMPT:", "FILE:", "NUL:", "SHRFAX:")


class PrinterTransportError(RuntimeError):
    """Structured printer communication error with explicit code and Arabic message."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _build_pjl_wrapped_pdf(
    pdf_bytes: bytes,
    *,
    job_name: str,
    paper_size: str = "A4",
    duplex_mode: str = "simplex",
    job_offset: bool = True,
) -> bytes:
    safe_job = _SAFE_PJL_RE.sub("_", job_name or "SMSP_EXAM_JOB")[:48] or "SMSP_JOB"
    p_upper = (paper_size or "A4").upper()
    pjl_paper = "A3" if "A3" in p_upper else ("A5" if "A5" in p_upper else "A4")

    lines = [
        "\x1b%-12345X@PJL",
        f'@PJL JOB NAME="{safe_job}"',
        "@PJL SET COPIES=1",
        f"@PJL SET PAPER={pjl_paper}",
    ]
    if duplex_mode in ("duplex_long", "duplex_short"):
        binding = "SHORTEDGE" if duplex_mode == "duplex_short" else "LONGEDGE"
        lines.append("@PJL SET DUPLEX=ON")
        lines.append(f"@PJL SET BINDING={binding}")
    else:
        lines.append("@PJL SET DUPLEX=OFF")
    if job_offset:
        lines.append("@PJL SET JOBOFFSET=ON")
    lines.append("@PJL ENTER LANGUAGE=PDF")

    header = ("\r\n".join(lines) + "\r\n").encode("ascii")
    footer = f'\r\n\x1b%-12345X@PJL EOJ NAME="{safe_job}"\r\n\x1b%-12345X'.encode("ascii")
    return header + pdf_bytes + footer


def _ipp_attr(tag: int, name: str, value: bytes) -> bytes:
    nb = name.encode("utf-8")
    return struct.pack(">BH", tag, len(nb)) + nb + struct.pack(">H", len(value)) + value


def _build_ipp_request(operation_id: int, printer_uri: str, job_name: str = "", pdf_bytes: bytes = b"") -> bytes:
    pkt = bytearray(struct.pack(">BBHIB", 1, 1, operation_id, 1, 0x01))  # IPP 1.1, req_id=1, op-attrs-tag
    pkt += _ipp_attr(0x47, "attributes-charset", b"utf-8")
    pkt += _ipp_attr(0x48, "attributes-natural-language", b"ar")
    pkt += _ipp_attr(0x45, "printer-uri", printer_uri.encode("utf-8"))
    pkt += _ipp_attr(0x42, "requesting-user-name", b"smsp-print-center")
    if job_name:
        pkt += _ipp_attr(0x42, "job-name", job_name.encode("utf-8")[:120])
    if pdf_bytes:
        pkt += _ipp_attr(0x49, "document-format", b"application/pdf")
    pkt.append(0x03)  # end-of-attributes-tag
    if pdf_bytes:
        pkt += pdf_bytes
    return bytes(pkt)


def _send_raw_9100(printer, pdf_bytes: bytes, *, job_name: str, paper_size: str) -> dict[str, Any]:
    host = (printer.host or "").strip()
    port = int(printer.port or 9100)
    if not host:
        raise PrinterTransportError("MISSING_HOST", "عنوان IP الطابعة غير محدّد.")

    payload = (
        _build_pjl_wrapped_pdf(
            pdf_bytes,
            job_name=job_name,
            paper_size=paper_size,
            duplex_mode=printer.duplex_mode or "simplex",
            job_offset=bool(printer.enable_job_offset),
        )
        if printer.use_pjl_headers
        else pdf_bytes
    )
    timeout = max(5, int(printer.timeout_seconds or 30))
    t0 = time.monotonic()
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(max(timeout, 60))
            mv = memoryview(payload)
            offset = 0
            total = len(payload)
            while offset < total:
                sock.sendall(mv[offset : offset + 65536])
                offset += 65536
            try:
                sock.shutdown(socket.SHUT_WR)
            except OSError:
                pass
    except socket.timeout as exc:
        raise PrinterTransportError("PRINTER_TIMEOUT", f"انتهت مهلة الاتصال بالطابعة ({host}:{port}).") from exc
    except OSError as exc:
        raise PrinterTransportError("PRINTER_UNREACHABLE", f"تعذّر الوصول إلى الطابعة ({host}:{port}): {exc}") from exc

    return {
        "transport": "raw_9100",
        "bytes_sent": len(payload),
        "elapsed_ms": int((time.monotonic() - t0) * 1000),
    }


def _send_ipp(printer, pdf_bytes: bytes, *, job_name: str) -> dict[str, Any]:
    host = (printer.host or "").strip()
    port = int(printer.port or 631)
    path = "/" + (printer.ipp_resource_path or "/ipp/print").lstrip("/")
    if not host:
        raise PrinterTransportError("MISSING_HOST", "عنوان IP طابعة IPP غير محدّد.")

    printer_uri = f"ipp://{host}:{port}{path}"
    body = _build_ipp_request(0x0002, printer_uri, job_name=job_name, pdf_bytes=pdf_bytes)
    timeout = max(5, int(printer.timeout_seconds or 30))
    t0 = time.monotonic()
    conn = http.client.HTTPConnection(host, port, timeout=max(timeout, 60))
    try:
        conn.request(
            "POST",
            path,
            body=body,
            headers={"Content-Type": "application/ipp", "Content-Length": str(len(body))},
        )
        resp = conn.getresponse()
        raw_resp = resp.read()
    except OSError as exc:
        raise PrinterTransportError("IPP_UNREACHABLE", f"تعذّر الاتصال بطابعة IPP ({host}:{port}{path}): {exc}") from exc
    finally:
        conn.close()

    if resp.status >= 400 or len(raw_resp) < 8:
        raise PrinterTransportError("IPP_HTTP_ERROR", f"رفضت طابعة IPP المهمة (HTTP {resp.status}).")
    ipp_status = struct.unpack(">H", raw_resp[2:4])[0]
    if ipp_status >= 0x0200:
        raise PrinterTransportError("IPP_REJECTED", f"رفضت الطابعة مهمة IPP برمز حالة (0x{ipp_status:04X}).")
    return {
        "transport": "ipp",
        "ipp_status": f"0x{ipp_status:04X}",
        "bytes_sent": len(pdf_bytes),
        "elapsed_ms": int((time.monotonic() - t0) * 1000),
    }


def discover_os_printers() -> list[dict[str, Any]]:
    """Auto-discover local OS printers (Windows Print Spooler or Linux/macOS CUPS)."""
    discovered: list[dict[str, Any]] = []
    if sys.platform == "win32":
        try:
            proc = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "Get-Printer | Select-Object Name,DriverName,PortName,PrinterStatus | ConvertTo-Json -Compress",
                ],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            raw = (proc.stdout or "").strip()
            if raw:
                parsed = json.loads(raw)
                items = parsed if isinstance(parsed, list) else [parsed]
                for item in items:
                    name = str(item.get("Name") or "").strip()
                    port_name = str(item.get("PortName") or "").strip()
                    driver = str(item.get("DriverName") or "").strip()
                    if not name:
                        continue
                    is_virtual = any(port_name.upper().startswith(p) for p in _VIRTUAL_PORT_PREFIXES) or (
                        "onenote" in name.lower() or "xps" in name.lower() or "print to pdf" in name.lower()
                    )
                    discovered.append({
                        "name": name,
                        "driver": driver,
                        "port": port_name,
                        "is_virtual_prompt": is_virtual,
                        "ready": not is_virtual,
                    })
        except (OSError, ValueError, subprocess.SubprocessError):
            return discovered
        return discovered

    lpstat_bin = shutil.which("lpstat")
    if lpstat_bin:
        try:
            proc = subprocess.run([lpstat_bin, "-p"], capture_output=True, text=True, timeout=8, check=False)
            for line in (proc.stdout or "").splitlines():
                parts = line.split()
                if len(parts) >= 2 and parts[0] == "printer":
                    discovered.append({
                        "name": parts[1],
                        "driver": "CUPS",
                        "port": "local-cups",
                        "is_virtual_prompt": False,
                        "ready": "disabled" not in line.lower(),
                    })
        except (OSError, subprocess.SubprocessError):
            return discovered
    return discovered


class _DOC_INFO_1W(ctypes.Structure):
    _fields_ = [
        ("pDocName", wintypes.LPWSTR),
        ("pOutputFile", wintypes.LPWSTR),
        ("pDatatype", wintypes.LPWSTR),
    ]


def _send_windows_spooler(printer_name: str, pdf_bytes: bytes, job_name: str) -> dict[str, Any]:
    for p in discover_os_printers():
        if p["name"].lower() == printer_name.lower() and p["is_virtual_prompt"]:
            raise PrinterTransportError(
                "VIRTUAL_PROMPT_PRINTER",
                f"الطابعة «{printer_name}» هي طابعة حفظ ملفات افتراضية تتطلب نافذة حفظ يدوية؛ "
                "استخدم خيار «توليد ملف PDF السريع» أو اختر طابعة فعلية متصلة بالشبكة/USB.",
            )

    sumatra = shutil.which("SumatraPDF") or shutil.which("SumatraPDF.exe")
    t0 = time.monotonic()
    if sumatra:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
            tf.write(pdf_bytes)
            tmp_pdf = tf.name
        try:
            res = subprocess.run(
                [sumatra, "-print-to", printer_name, "-silent", tmp_pdf],
                capture_output=True,
                text=True,
                timeout=90,
                check=False,
            )
            if res.returncode != 0:
                raise PrinterTransportError("SPOOLER_ERROR", f"فشل إرسال الملف للطابعة «{printer_name}».")
        finally:
            Path(tmp_pdf).unlink(missing_ok=True)
        return {"transport": "os_spooler_sumatra", "bytes_sent": len(pdf_bytes), "elapsed_ms": int((time.monotonic() - t0) * 1000)}

    winspool = ctypes.WinDLL("winspool.drv", use_last_error=True)
    h_printer = wintypes.HANDLE()
    if not winspool.OpenPrinterW(wintypes.LPWSTR(printer_name), ctypes.byref(h_printer), None):
        err = ctypes.get_last_error()
        raise PrinterTransportError("PRINTER_NOT_FOUND", f"تعذّر فتح الطابعة المحلية «{printer_name}» (WinError {err}).")

    try:
        doc_info = _DOC_INFO_1W(wintypes.LPWSTR(job_name or "SMSP_PDF"), None, wintypes.LPWSTR("RAW"))
        job_id = winspool.StartDocPrinterW(h_printer, 1, ctypes.byref(doc_info))
        if job_id <= 0:
            err = ctypes.get_last_error()
            raise PrinterTransportError("STARTDOC_FAILED", f"رفض طابور ويندوز بدء المهمة على «{printer_name}» (WinError {err}).")
        try:
            winspool.StartPagePrinter(h_printer)
            written = wintypes.DWORD(0)
            buf = ctypes.create_string_buffer(pdf_bytes, len(pdf_bytes))
            ok = winspool.WritePrinter(h_printer, buf, len(pdf_bytes), ctypes.byref(written))
            winspool.EndPagePrinter(h_printer)
            if not ok or int(written.value) != len(pdf_bytes):
                raise PrinterTransportError("WRITE_FAILED", f"تعذّر إكمال كتابة البيانات إلى الطابعة «{printer_name}».")
        finally:
            winspool.EndDocPrinter(h_printer)
    finally:
        winspool.ClosePrinter(h_printer)

    return {"transport": "os_spooler_raw", "bytes_sent": len(pdf_bytes), "elapsed_ms": int((time.monotonic() - t0) * 1000)}


def _send_cups_spooler(printer_name: str, pdf_bytes: bytes, job_name: str, paper_size: str) -> dict[str, Any]:
    lp_bin = shutil.which("lp")
    if not lp_bin:
        raise PrinterTransportError("CUPS_MISSING", "أداة الطباعة المحلية (CUPS lp) غير مثبّتة على الخادم.")
    media = "A3" if "A3" in (paper_size or "").upper() else ("A5" if "A5" in (paper_size or "").upper() else "A4")
    t0 = time.monotonic()
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
        tf.write(pdf_bytes)
        tmp_pdf = tf.name
    try:
        proc = subprocess.run(
            [lp_bin, "-d", printer_name, "-t", job_name or "SMSP_JOB", "-o", f"media={media}", tmp_pdf],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "").strip()
            raise PrinterTransportError("CUPS_ERROR", f"فشل إرسال المهمة لطابور CUPS ({printer_name}): {detail}")
    finally:
        Path(tmp_pdf).unlink(missing_ok=True)
    return {"transport": "os_spooler_cups", "bytes_sent": len(pdf_bytes), "elapsed_ms": int((time.monotonic() - t0) * 1000)}


def dispatch_pdf_to_printer(printer, pdf_bytes: bytes, *, job_name: str, paper_size: str = "A4") -> dict[str, Any]:
    """Send a rendered Vector PDF directly to `printer` using its configured LAN/OS protocol."""
    if not pdf_bytes or not pdf_bytes.startswith(b"%PDF"):
        raise PrinterTransportError("INVALID_PDF", "ملف الطباعة المولّد غير صالح للإرسال.")
    ctype = printer.connection_type
    if ctype == "raw_9100":
        return _send_raw_9100(printer, pdf_bytes, job_name=job_name, paper_size=paper_size)
    if ctype == "ipp":
        return _send_ipp(printer, pdf_bytes, job_name=job_name)
    if ctype == "os_spooler":
        pname = (printer.os_printer_name or "").strip()
        if not pname:
            raise PrinterTransportError("MISSING_OS_PRINTER", "يرجى تحديد اسم الطابعة المحلية في نظام التشغيل.")
        if sys.platform == "win32":
            return _send_windows_spooler(pname, pdf_bytes, job_name)
        return _send_cups_spooler(pname, pdf_bytes, job_name, paper_size)
    raise PrinterTransportError("UNSUPPORTED_PROTOCOL", f"بروتوكول الاتصال ({ctype}) غير مدعوم.")


def check_printer_health(printer) -> dict[str, Any]:
    """Actively probe `printer` connectivity and return structured status + latency."""
    t0 = time.monotonic()
    ctype = printer.connection_type
    timeout = max(3, min(15, int(printer.timeout_seconds or 10)))

    if ctype == "raw_9100":
        host = (printer.host or "").strip()
        port = int(printer.port or 9100)
        if not host:
            return {"online": False, "status": "error", "message": "عنوان IP غير محدّد.", "latency_ms": 0}
        try:
            with socket.create_connection((host, port), timeout=timeout):
                ms = int((time.monotonic() - t0) * 1000)
                return {"online": True, "status": "online", "message": f"متصلة وجاهزة عبر TCP {host}:{port} ({ms}ms)", "latency_ms": ms}
        except OSError as exc:
            return {"online": False, "status": "offline", "message": f"تعذّر الاتصال بـ {host}:{port} ({exc})", "latency_ms": 0}

    if ctype == "ipp":
        host = (printer.host or "").strip()
        port = int(printer.port or 631)
        path = "/" + (printer.ipp_resource_path or "/ipp/print").lstrip("/")
        if not host:
            return {"online": False, "status": "error", "message": "عنوان IP غير محدّد.", "latency_ms": 0}
        body = _build_ipp_request(0x000B, f"ipp://{host}:{port}{path}")
        conn = http.client.HTTPConnection(host, port, timeout=timeout)
        try:
            conn.request("POST", path, body=body, headers={"Content-Type": "application/ipp", "Content-Length": str(len(body))})
            resp = conn.getresponse()
            raw = resp.read()
            ms = int((time.monotonic() - t0) * 1000)
            if resp.status < 400 and len(raw) >= 8 and struct.unpack(">H", raw[2:4])[0] < 0x0200:
                return {"online": True, "status": "online", "message": f"طابعة IPP متصلة وجاهزة ({ms}ms)", "latency_ms": ms}
            return {"online": False, "status": "error", "message": f"استجابة غير متوقعة من طابعة IPP (HTTP {resp.status})", "latency_ms": ms}
        except OSError as exc:
            return {"online": False, "status": "offline", "message": f"تعذّر الوصول لطابعة IPP: {exc}", "latency_ms": 0}
        finally:
            conn.close()

    if ctype == "os_spooler":
        pname = (printer.os_printer_name or "").strip()
        found = next((p for p in discover_os_printers() if p["name"].lower() == pname.lower()), None)
        ms = int((time.monotonic() - t0) * 1000)
        if not found:
            return {"online": False, "status": "offline", "message": f"الطابعة المحلية «{pname}» غير موجودة في النظام.", "latency_ms": ms}
        if found["is_virtual_prompt"]:
            return {
                "online": False,
                "status": "error",
                "message": f"الطابعة «{pname}» افتراضية لحفظ الملفات (تتطلب نافذة حفظ يدوية) — اختر طابعة فعلية.",
                "latency_ms": ms,
            }
        return {"online": True, "status": "online", "message": f"الطابعة المحلية «{pname}» متاحة وجاهزة في النظام.", "latency_ms": ms}

    return {"online": False, "status": "error", "message": "نوع الاتصال غير معروف.", "latency_ms": 0}
