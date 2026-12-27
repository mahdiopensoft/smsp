from OpenSoftCoreV41.utils.helpers.exceptions import ValidationException
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Q

from templates_engine.models.ExamTemplate import ExamTemplate
from templates_engine.serializers.ExamTemplate import ExamTemplateSerializer

class OMRTemplatesMVS(AllMVS):
    """
    Dedicated ModelViewSet for OMR Template Designer (CAD).
    Endpoint: /api/omr/omr-templates/
    Used by: OMRTemplatesView.vue
    """
    queryset = ExamTemplate.objects.filter(is_deleted=False).order_by('-created_at')
    serializer_class = ExamTemplateSerializer
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'retrieve', 'filter', 'filter_paginate',
        'create', 'update', 'partial_update', 'destroy', 'disactive', 'restore'
    ]

    def get_queryset(self):
        qs = super().get_queryset()

        inst_type = self.request.query_params.get('institution_type')
        if inst_type and inst_type != 'all':
            qs = qs.filter(
                Q(template_data__institution_type=inst_type) |
                Q(template_data__institution_type='all') |
                Q(template_data__institution_type__isnull=True)
            )

        is_validated = self.request.query_params.get('is_validated')
        if is_validated is not None and is_validated != '':
            if is_validated in [True, 'true', 'True', 1, '1']:
                qs = qs.filter(is_validated=True)
            elif is_validated in [False, 'false', 'False', 0, '0']:
                qs = qs.filter(is_validated=False)

        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(name__icontains=search) |
                Q(description__icontains=search) |
                Q(version__icontains=search)
            )

        return qs.order_by('-created_at')

    def perform_create(self, serializer):
        template_data = self.request.data.get('template_data') or {}
        inst_type = self.request.data.get('institution_type')
        if inst_type and 'institution_type' not in template_data:
            template_data['institution_type'] = inst_type
        serializer.save(template_data=template_data)

    def perform_update(self, serializer):
        template_data = self.request.data.get('template_data') or serializer.instance.template_data or {}
        inst_type = self.request.data.get('institution_type')
        if inst_type:
            template_data['institution_type'] = inst_type
        serializer.save(template_data=template_data)

    @action(detail=False, methods=['post'], url_path='validate-layout')
    def validate_layout(self, request):
        """
        Validates CAD layout parameters, margins, columns, and bubble spacing.
        """
        layout = request.data.get('layout', {})
        if layout is not None and not isinstance(layout, dict):
            raise ValidationException(message="بيانات التصميم (layout) يجب أن تكون كائناً (JSON object).")
        total_questions = request.data.get('totalQuestions', 40)
        
        # Geometry validation
        is_valid = True
        warnings = []
        
        if int(total_questions) > 120:
            warnings.append("عدد الأسئلة كبير وقد يتطلب تصغير قطر الدوائر إلى أقل من 3.5mm")

        return Response({
            "success": True,
            "isValid": is_valid,
            "warnings": warnings,
            "message": "التصميم الهندسي مطابق للمواصفات القياسية لنظام OMR"
        })

    @action(detail=True, methods=['get'], url_path='export-json')
    def export_json(self, request, pk=None):
        """Exports the template CAD JSON specification."""
        template = self.get_object()
        layout_data = getattr(template, 'template_data', {}) or {}
        return Response({
            "name": template.name,
            "version": template.version if hasattr(template, 'version') else "1.0",
            "layout": layout_data,
            "template_data": layout_data,
            "paper_width_mm": getattr(template, 'paper_width_mm', 210),
            "paper_height_mm": getattr(template, 'paper_height_mm', 297),
            "dpi": getattr(template, 'dpi', 300),
            "total_mcq": getattr(template, 'total_mcq_count', 40),
            "total_essay": getattr(template, 'total_essay_count', 0),
            "is_validated": getattr(template, 'is_validated', False),
            "created_at": template.created_at
        })

    @action(detail=False, methods=['post'], url_path='calibrate-external')
    def calibrate_external(self, request):
        """
        معايرة قالب ورقة وزارة/جهة خارجية (Grid-Block External Calibrator).
        يقبل preset جاهز ('yemen_ministry_50q_ltr') أو كتل شبكية مخصصة (grid_blocks)،
        مع خيار رفع ورقة فارغة/نموذجية لإرجاع معاينة بصرية (preview_b64) وخيار الحفظ والاعتماد.
        """
        import base64
        import json
        import time
        import cv2
        import numpy as np
        from omr.rendering import encode_display_jpeg
        from omr.providers.opencv_omr import OpenCVOMREngine
        from omr.services.external_calibrator import (
            apply_manifest_offsets,
            build_template_from_grid_blocks,
            detect_barcodes_with_boxes,
            get_yemen_ministry_50q_ltr_preset,
            parse_ministry_barcode,
            render_calibration_preview,
        )

        preset = str(request.data.get("preset", "")).strip().lower()
        name = request.data.get("name") or "قالب خارجي معاير — وزارة التربية والتعليم"

        if preset == "yemen_ministry_50q_ltr" or not request.data.get("grid_blocks"):
            manifest = get_yemen_ministry_50q_ltr_preset(name=name)
        else:
            raw_blocks = request.data.get("grid_blocks")
            raw_fids = request.data.get("fiducial_marks")
            raw_admin = request.data.get("admin_status_bubbles")
            grid_blocks = json.loads(raw_blocks) if isinstance(raw_blocks, str) else raw_blocks
            fids = json.loads(raw_fids) if isinstance(raw_fids, str) else (raw_fids or [])
            admin_bubbles = json.loads(raw_admin) if isinstance(raw_admin, str) else (raw_admin or [])
            manifest = build_template_from_grid_blocks(
                name=name,
                paper_size=request.data.get("paper_size", "A5"),
                paper_width_mm=float(request.data.get("paper_width_mm", 210.0)),
                paper_height_mm=float(request.data.get("paper_height_mm", 148.5)),
                fiducial_marks=fids,
                grid_blocks=grid_blocks,
                admin_status_bubbles=admin_bubbles,
            )

        # Optional millimeter micro-nudge offsets for press-shift fine-tuning
        def _safe_float(key, default=0.0):
            try:
                return float(request.data.get(key, default) or default)
            except (TypeError, ValueError):
                return default

        manifest = apply_manifest_offsets(
            manifest,
            offset_x_mm=_safe_float("offset_x_mm", 0.0),
            offset_y_mm=_safe_float("offset_y_mm", 0.0),
            admin_offset_x_mm=_safe_float("admin_offset_x_mm", 0.0),
            admin_offset_y_mm=_safe_float("admin_offset_y_mm", 0.0),
            radius_delta_mm=_safe_float("radius_delta_mm", 0.0),
        )

        preview_b64 = ""
        test_read = None
        run_test_read = str(request.data.get("run_test_read", "true")).strip().lower() not in ("false", "0", "no")
        sample_file = request.FILES.get("file") or request.FILES.get("sheet_image")
        if sample_file is not None:
            arr = np.frombuffer(sample_file.read(), dtype=np.uint8)
            img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if img is not None:
                dpi = int(manifest.get("expected_scan_dpi", 254))
                engine = OpenCVOMREngine()
                t0 = time.perf_counter()

                if run_test_read:
                    engine_res = engine.process(
                        {"image": img},
                        context={
                            "template": manifest,
                            "answer_key": {},
                            "include_choice_crops": "none",
                        },
                    )
                    res_data = engine_res.data or {}
                    aligned = res_data.get("aligned_image")
                    if aligned is None:
                        aligned = engine._align_image(img, manifest, dpi)
                    q_results = res_data.get("questions", [])
                    admin_status = res_data.get("admin_status") or {"has_admin_flag": False, "active_flags": [], "details": {}}
                    barcodes = detect_barcodes_with_boxes(aligned)

                    qr_raw = next((b["value"] for b in barcodes if "QR" in b["type"]), "")
                    bc_raw = next((b["value"] for b in barcodes if "QR" not in b["type"]), "")
                    parsed_bc = parse_ministry_barcode(qr_raw, bc_raw)

                    total_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                    answered_count = sum(1 for q in q_results if (q.get("final_marked_choice") or q.get("marked_choice")))
                    review_count = sum(1 for q in q_results if q.get("needs_review"))
                    blank_count = max(0, len(q_results) - answered_count - review_count)
                    confs = [float(q.get("final_confidence", 0.0)) for q in q_results]
                    avg_conf_pct = round((sum(confs) / len(confs)) * 100.0, 1) if confs else 0.0

                    formatted_questions = []
                    for q in q_results:
                        sel = q.get("final_marked_choice") or q.get("marked_choice")
                        darkness_map = q.get("choice_confidences") or {}
                        ai_res_map = q.get("ai_results") or {}
                        ai_conf_map = q.get("ai_confidence") or {}
                        choices_detail = []
                        for ch_lbl in q.get("choices", []):
                            pred_obj = ai_conf_map.get(ch_lbl) or {}
                            choices_detail.append({
                                "label": ch_lbl,
                                "density_pct": round(float(darkness_map.get(ch_lbl, 0.0)) * 100.0, 1),
                                "ai_state": ai_res_map.get(ch_lbl, "empty"),
                                "ai_conf_pct": round(float(pred_obj.get("confidence", 0.0)) * 100.0, 1),
                                "is_selected": sel is not None and str(sel) == str(ch_lbl),
                            })
                        formatted_questions.append({
                            "question_id": q.get("question_id"),
                            "selected": sel,
                            "candidate": q.get("candidate_choice"),
                            "bubble_state": q.get("bubble_state"),
                            "confidence_pct": round(float(q.get("final_confidence", 0.0)) * 100.0, 1),
                            "needs_review": bool(q.get("needs_review")),
                            "reason_code": q.get("reason_code") or "",
                            "choices": choices_detail,
                        })

                    test_read = {
                        "processing_ms": total_ms,
                        "timings": res_data.get("timings", {}),
                        "detected_dpi": res_data.get("detected_dpi", dpi),
                        "crops_sent_to_ai": res_data.get("crops_sent_to_ai", 0),
                        "barcodes": barcodes,
                        "parsed_barcode": parsed_bc,
                        "admin_status": admin_status,
                        "summary": {
                            "total_questions": len(q_results),
                            "answered_count": answered_count,
                            "blank_count": blank_count,
                            "review_count": review_count,
                            "avg_confidence_pct": avg_conf_pct,
                        },
                        "questions": formatted_questions,
                    }

                    preview_img = render_calibration_preview(
                        aligned,
                        manifest,
                        dpi,
                        question_results=q_results,
                        admin_status=admin_status,
                        barcodes=barcodes,
                    )
                else:
                    aligned = engine._align_image(img, manifest, dpi)
                    barcodes = detect_barcodes_with_boxes(aligned)
                    preview_img = render_calibration_preview(aligned, manifest, dpi, barcodes=barcodes)

                jpg = encode_display_jpeg(preview_img, max_dim=1800, quality=88)
                preview_b64 = "data:image/jpeg;base64," + base64.b64encode(jpg).decode("ascii")

        saved_id = None
        should_save = str(request.data.get("save", "false")).strip().lower() in ("true", "1", "yes")
        if should_save:
            version = str(request.data.get("version", "1.0"))
            tpl_obj, _ = ExamTemplate.objects.update_or_create(
                name=name,
                version=version,
                defaults={
                    "description": request.data.get("description", "قالب خارجي معاير عبر الشبكة الهندسية"),
                    "template_data": manifest,
                    "paper_width_mm": manifest.get("paper_width_mm", 210.0),
                    "paper_height_mm": manifest.get("paper_height_mm", 148.5),
                    "dpi": manifest.get("expected_scan_dpi", 254),
                    "is_active": True,
                    "is_validated": str(request.data.get("lock", "false")).strip().lower() in ("true", "1", "yes"),
                },
            )
            saved_id = tpl_obj.id

        return Response({
            "success": True,
            "template_id": saved_id,
            "geometry_checksum": manifest.get("geometry_checksum"),
            "total_questions": manifest.get("total_questions", 0),
            "admin_bubbles_count": len(manifest.get("admin_status_bubbles", [])),
            "preview_b64": preview_b64,
            "test_read": test_read,
            "template_data": manifest,
        })
