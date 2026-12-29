"""
Automated verification & 1,000-sheet benchmark for:
  1. PDF Form XObject Overlay Engine (VDP deduplication, Arabic text, speed & size).
  2. Pure-vector SVG QR & Code-128B Mod-103 OMR decoder compatibility.
  3. Direct LAN TCP Port 9100 + PJL (`JOBOFFSET=ON`) transport & honest error handling.
  4. `DirectPrintJob` lifecycle: keeps envelopes in `PRINTING` until explicit confirmation.
"""
from __future__ import annotations

import io
import os
from pathlib import Path
import re
import socket
import sys
import threading
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

import django  # noqa: E402
django.setup()

from django.db import close_old_connections, transaction  # noqa: E402
import pypdf  # noqa: E402

from exams.models.DirectPrintJob import DirectPrintJob  # noqa: E402
from exams.models.Exam import Exam  # noqa: E402
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope  # noqa: E402
from exams.models.PrinterDevice import PrinterDevice  # noqa: E402
from exams.services.printing.center_print_pipeline import (  # noqa: E402
    confirm_job_envelopes_printed,
    enqueue_direct_print_job,
    save_job_template_bundle,
)
from exams.services.printing.pdf_xobject_overlay import (  # noqa: E402
    render_vdp_xobject_packet_pdf,
)
from exams.services.printing.printer_transports import (  # noqa: E402
    PrinterTransportError,
    check_printer_health,
    dispatch_pdf_to_printer,
)
from exams.services.printing.vector_codes_svg import (  # noqa: E402
    build_code128_inline_svg,
    build_qr_inline_svg,
)
from omr.api import _decode_code128_widths  # noqa: E402


class _LoopbackRaw9100Server:
    """Ephemeral TCP 9100 mock industrial printer capturing raw PJL + PDF payloads."""

    def __init__(self) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(5)
        self.port = self.sock.getsockname()[1]
        self.received_jobs: list[bytes] = []
        self._stop = False
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self) -> None:
        self.sock.settimeout(0.5)
        while not self._stop:
            try:
                conn, _ = self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            chunks: list[bytes] = []
            with conn:
                while True:
                    data = conn.recv(65536)
                    if not data:
                        break
                    chunks.append(data)
            if chunks:
                self.received_jobs.append(b"".join(chunks))

    def close(self) -> None:
        self._stop = True
        try:
            self.sock.close()
        except OSError:
            pass
        self._thread.join(timeout=2)


class XObjectVdpAndDirectPrintTests(unittest.TestCase):
    def test_vector_qr_and_code128_mod103_accuracy(self):
        qr_svg = build_qr_inline_svg("7P.3N1534571")
        self.assertIn("<svg", qr_svg)
        self.assertIn("<path", qr_svg)
        self.assertLess(len(qr_svg), 2500)

        bc_payload = "EXAM_12_VER_A_SEAT_120005"
        bc_svg = build_code128_inline_svg(bc_payload, quiet_modules=10)
        self.assertIn("<svg", bc_svg)
        # Reconstruct bar/space widths from SVG path `M{x},0h{w}v10h-{w}z` and verify with OMR Code-128 decoder
        bars = [(int(m.group(1)), int(m.group(2))) for m in re.finditer(r"M(\d+),0h(\d+)v10", bc_svg)]
        widths: list[int] = []
        for idx, (bx, bw) in enumerate(bars):
            widths.append(bw)
            if idx + 1 < len(bars):
                space_w = bars[idx + 1][0] - (bx + bw)
                widths.append(space_w)
        decoded = _decode_code128_widths(widths)
        self.assertEqual(decoded, bc_payload)

    def test_1000_sheets_xobject_vdp_benchmark_and_deduplication(self):
        questions_html = "".join(
            f'<div style="border-bottom:1px solid #333;padding:2mm;">سؤال رقم ({i}): ما هي عاصمة الجمهورية اليمنية؟ (أ) صنعاء (ب) عدن (ج) تعز (د) مأرب</div>'
            for i in range(1, 36)
        )
        base_templates = {
            str(m): (
                f'<div style="width:420mm;height:296.5mm;padding:6mm;box-sizing:border-box;border:2px solid #000;overflow:hidden;">'
                f'<h2>نموذج الاختبار الوزاري ({code})</h2>{questions_html}</div>'
            )
            for m, code in ((1, "A"), (2, "B"), (3, "C"), (4, "D"))
        }
        slot_boxes = {
            str(m): {
                "slots": {
                    "student_name": {"left_pct": 62.0, "top_pct": 4.0, "width_pct": 25.0, "height_pct": 4.0, "font_px": 15},
                    "seat_number": {"left_pct": 45.0, "top_pct": 4.0, "width_pct": 14.0, "height_pct": 4.0, "font_px": 17},
                    "secret_number": {"left_pct": 33.0, "top_pct": 4.0, "width_pct": 10.0, "height_pct": 4.0, "font_px": 15},
                    "qr_code": {"left_pct": 5.0, "top_pct": 3.0, "width_pct": 5.0, "height_pct": 7.0, "font_px": 12},
                },
                "watermarks": [[{"left_pct": 75.0, "top_pct": 55.0, "font_px": 30}]],
            }
            for m in (1, 2, 3, 4)
        }
        roster = [
            {
                "version_id": str((i % 4) + 1),
                "student_name": f"طالب اختبار رقم {i + 1}",
                "seat_number": str(1200001 + i),
                "secret_number": str(5001 + i),
                "watermark": str(1200001 + i),
                "qr_value": f"7P.{(i % 4) + 1}N{1200001 + i}",
            }
            for i in range(1000)
        ]

        t0 = time.monotonic()
        pdf_bytes = render_vdp_xobject_packet_pdf(
            rewritten_base_templates=base_templates,
            slot_boxes=slot_boxes,
            roster=roster,
            rewritten_css="",
            font_face_css="",
            width_mm=420.0,
            height_mm=297.0,
            title="Benchmark_1000_Sheets",
        )
        elapsed_s = time.monotonic() - t0
        size_mb = len(pdf_bytes) / (1024 * 1024)
        print(f"\n[BENCHMARK] 1,000 A3 Question Sheets => {elapsed_s:.2f}s | Size = {size_mb:.2f} MB")

        reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
        self.assertEqual(len(reader.pages), 1000)
        self.assertLess(size_mb, 8.0, "Shared Form XObject PDF for 1,000 sheets must remain compact (<8 MB)")

        # Verify shared Form XObject indirect reference reuse between pages using the same model
        xobj_p0 = reader.pages[0]["/Resources"]["/XObject"]
        xobj_p4 = reader.pages[4]["/Resources"]["/XObject"]
        key0 = next(iter(xobj_p0.keys()))
        self.assertEqual(xobj_p0.raw_get(key0), xobj_p4.raw_get(key0))

        self.assertIn("1200001", reader.pages[0].extract_text())
        self.assertIn("1200500", reader.pages[499].extract_text())
        self.assertIn("1201000", reader.pages[999].extract_text())

    def test_vdp_alias_and_unused_models_excluded_and_deduped(self):
        from exams.services.printing.pdf_xobject_overlay import render_vdp_from_request_data

        shared_omr = '<div style="width:210mm;height:148mm;border:1px solid #000;">OMR Master</div>'
        unused_huge = '<div style="width:210mm;height:148mm;">' + ('X' * 50000) + '</div>'
        templates = {"1": shared_omr, "2": "@alias:1", "3": shared_omr, "99": unused_huge}
        slot_boxes = {
            "1": {"slots": {"seat_number": {"left_pct": 50, "top_pct": 50, "width_pct": 20, "height_pct": 8, "font_px": 14}}, "watermarks": []},
        }
        roster = [
            {"version_id": "1", "seat_number": "1001"},
            {"version_id": "2", "seat_number": "1002"},
            {"version_id": "3", "seat_number": "1003"},
        ]
        rendered_keys: list[str] = []
        mem_cache: dict[str, bytes] = {}
        pdf_bytes = render_vdp_from_request_data(
            templates=templates,
            slot_boxes=slot_boxes,
            roster=roster,
            extra_css="",
            report_start_html="",
            report_end_html="",
            title="OMR_Dedup_Check",
            width_mm=210.0,
            height_mm=148.5,
            rewrite_fn=lambda txt, _c: txt,
            html_pdf_fn=lambda *a, **k: b"",
            cache_reader=lambda k: mem_cache.get(k),
            cache_writer=lambda k, v: (rendered_keys.append(k), mem_cache.__setitem__(k, v)),
        )
        reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
        self.assertEqual(len(reader.pages), 3)
        # All 3 versions share ONE identical OMR Master Form XObject (rendered once, never rendered unused "99")
        master_writes = [k for k in rendered_keys if k.startswith("master_")]
        self.assertEqual(len(master_writes), 1)
        x0 = reader.pages[0]["/Resources"]["/XObject"]
        x1 = reader.pages[1]["/Resources"]["/XObject"]
        x2 = reader.pages[2]["/Resources"]["/XObject"]
        k0, k1, k2 = next(iter(x0.keys())), next(iter(x1.keys())), next(iter(x2.keys()))
        self.assertEqual(x0.raw_get(k0), x1.raw_get(k1))
        self.assertEqual(x0.raw_get(k0), x2.raw_get(k2))

    def test_vdp_fails_loudly_on_missing_or_empty_version_template(self):
        from exams.services.printing.pdf_xobject_overlay import render_vdp_from_request_data

        base_kw = dict(slot_boxes={"1": {"slots": {}, "watermarks": []}}, extra_css="", report_start_html="",
                       report_end_html="", title="MissingCheck", width_mm=210.0, height_mm=148.5,
                       rewrite_fn=lambda t, _c: t, html_pdf_fn=lambda *a, **k: b"")
        for bad_tpls, bad_roster in (
            ({"1": "<div>OK</div>"}, [{"version_id": "1"}, {"version_id": "11"}]),
            ({"1": "<div>OK</div>", "2": "   "}, [{"version_id": "1"}, {"version_id": "2"}]),
            ({"1": "<div>OK</div>", "2": "@alias:99"}, [{"version_id": "1"}, {"version_id": "2"}]),
        ):
            with self.assertRaises(ValueError):
                render_vdp_from_request_data(templates=bad_tpls, roster=bad_roster, **base_kw)

    def test_vdp_preserves_decoded_stream_nested_form_xobjects_for_filtered_images(self):
        """Regression: Chromium wraps `mix-blend-mode:multiply; filter:contrast(...)` PNGs in uncompressed DecodedStreamObject Form XObjects."""
        import base64
        from PIL import Image

        buf = io.BytesIO()
        Image.new("RGBA", (64, 24), (20, 40, 200, 255)).save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        tpl = (
            '<div style="width:210mm;height:296mm;background:#fff;">'
            f'<img src="data:image/png;base64,{b64}" style="width:120mm;height:auto;filter:contrast(1.06);mix-blend-mode:multiply;display:block;" />'
            "</div>"
        )
        pdf_bytes = render_vdp_xobject_packet_pdf(
            rewritten_base_templates={"1": tpl},
            slot_boxes={"1": {"slots": {"seat_number": {"left_pct": 50, "top_pct": 10, "width_pct": 20, "height_pct": 5, "font_px": 14}}, "watermarks": []}},
            roster=[{"version_id": "1", "seat_number": "900065"}],
            rewritten_css="",
            font_face_css="",
            width_mm=210.0,
            height_mm=297.0,
            title="Filtered_PNG_Regression",
        )
        reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
        self.assertEqual(len(reader.pages), 1)
        nested_forms_checked = 0
        image_xobjs_found = 0

        def _walk_xobjs(node):
            nonlocal nested_forms_checked, image_xobjs_found
            res = node.get("/Resources")
            if not res:
                return
            xmap = res.get_object().get("/XObject")
            if not xmap:
                return
            for _, ref in xmap.get_object().items():
                obj = ref.get_object()
                if obj.get("/Subtype") == "/Form":
                    nested_forms_checked += 1
                    self.assertGreater(len(obj.get_data()), 0, "Nested Form XObject stream must NOT be wiped to 0 bytes")
                    _walk_xobjs(obj)
                elif obj.get("/Subtype") == "/Image":
                    image_xobjs_found += 1

        _walk_xobjs(reader.pages[0])
        self.assertGreaterEqual(nested_forms_checked, 1)
        self.assertGreaterEqual(image_xobjs_found, 1)

    def test_raw_9100_pjl_transport_and_honest_failure(self):
        # Clean up any leftover record from an earlier interrupted run before starting atomic rollback block
        DirectPrintJob._base_manager.filter(printer__name="Temp_LAN_Printer_Lifecycle").delete()
        PrinterDevice._base_manager.filter(name="Temp_LAN_Printer_Lifecycle").delete()
        ExamPrintEnvelope._base_manager.filter(envelope_code="ENV-TEST-99").delete()

        srv = _LoopbackRaw9100Server()
        try:
            printer = PrinterDevice(
                name="Test_Ricoh_9100",
                connection_type=PrinterDevice.ConnectionType.RAW_9100,
                host="127.0.0.1",
                port=srv.port,
                use_pjl_headers=True,
                enable_job_offset=True,
                duplex_mode="simplex",
                timeout_seconds=5,
            )
            health = check_printer_health(printer)
            self.assertTrue(health["online"])

            fake_pdf = b"%PDF-1.7\n1 0 obj<<>>endobj\n%%EOF"
            res = dispatch_pdf_to_printer(printer, fake_pdf, job_name="ENV_704_01", paper_size="A3")
            self.assertEqual(res["transport"], "raw_9100")
            deadline = time.monotonic() + 2.0
            while len(srv.received_jobs) < 1 and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertEqual(len(srv.received_jobs), 1)
            wire = srv.received_jobs[0]
            self.assertIn(b"@PJL SET PAPER=A3", wire)
            self.assertIn(b"@PJL SET JOBOFFSET=ON", wire)
            self.assertIn(b"%PDF-1.7", wire)
        finally:
            srv.close()

        # After closing server, transport MUST raise explicit PrinterTransportError (no silent failure)
        dead_printer = PrinterDevice(
            name="Dead_Printer",
            connection_type=PrinterDevice.ConnectionType.RAW_9100,
            host="127.0.0.1",
            port=srv.port,
            timeout_seconds=2,
        )
        with self.assertRaises(PrinterTransportError) as ctx:
            dispatch_pdf_to_printer(dead_printer, b"%PDF-1.7\n%%EOF", job_name="FAIL_TEST")
        self.assertEqual(ctx.exception.code, "PRINTER_UNREACHABLE")

    def test_job_keeps_envelope_in_printing_until_explicit_confirmation(self):
        close_old_connections()
        exam = Exam.objects.filter(is_deleted=False).first()
        if not exam:
            self.skipTest("No Exam record in DB for job lifecycle check")

        # Clean up any leftover record from an earlier interrupted run before starting atomic rollback block
        DirectPrintJob._base_manager.filter(printer__name="Temp_LAN_Printer_Lifecycle").delete()
        PrinterDevice._base_manager.filter(name="Temp_LAN_Printer_Lifecycle").delete()
        ExamPrintEnvelope._base_manager.filter(envelope_code="ENV-TEST-99").delete()

        srv = _LoopbackRaw9100Server()
        try:
            with transaction.atomic():
                printer = PrinterDevice.objects.create(
                    name="Temp_LAN_Printer_Lifecycle",
                    connection_type=PrinterDevice.ConnectionType.RAW_9100,
                    host="127.0.0.1",
                    port=srv.port,
                )
                env = ExamPrintEnvelope.objects.create(
                    exam=exam,
                    envelope_number=99,
                    total_envelopes_in_center=1,
                    global_sequence=99,
                    envelope_code="ENV-TEST-99",
                    students_count=1,
                    total_sheets=1,
                    status=ExamPrintEnvelope.Status.PLANNED,
                    label_printed=False,
                )
                ref = DirectPrintJob.generate_reference_code()
                save_job_template_bundle(ref, {"templates": {}, "slot_boxes": {}, "extra_css": ""})
                job = DirectPrintJob.objects.create(
                    reference_code=ref,
                    exam=exam,
                    printer=printer,
                    execution_mode=DirectPrintJob.ExecutionMode.DIRECT_PRINTER,
                    job_scope=DirectPrintJob.JobScope.SINGLE_ENVELOPE,
                    document_track=DirectPrintJob.DocumentTrack.ENVELOPE_COVERS,
                    envelope_ids=[env.id],
                    total_envelopes=1,
                    total_sheets=1,
                    items_progress=[{"envelope_id": env.id, "envelope_code": env.envelope_code, "sheets": 1, "status": "pending"}],
                )
                enqueue_direct_print_job(job.id, run_sync=True)
                job.refresh_from_db()
                env.refresh_from_db()

                self.assertEqual(job.status, DirectPrintJob.Status.AWAITING_CONFIRMATION)
                self.assertEqual(env.status, ExamPrintEnvelope.Status.PRINTING)
                self.assertFalse(env.label_printed)

                confirm_job_envelopes_printed(job, user=None)
                job.refresh_from_db()
                env.refresh_from_db()
                self.assertEqual(job.status, DirectPrintJob.Status.COMPLETED)
                self.assertTrue(env.label_printed)
                transaction.set_rollback(True)
        finally:
            srv.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
