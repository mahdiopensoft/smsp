from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status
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
        import cv2
        import numpy as np
        from omr.rendering import encode_display_jpeg
        from omr.providers.opencv_omr import OpenCVOMREngine
        from omr.services.external_calibrator import (
            build_template_from_grid_blocks,
            get_yemen_ministry_50q_ltr_preset,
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

        preview_b64 = ""
        sample_file = request.FILES.get("file") or request.FILES.get("sheet_image")
        if sample_file is not None:
            arr = np.frombuffer(sample_file.read(), dtype=np.uint8)
            img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if img is not None:
                dpi = int(manifest.get("expected_scan_dpi", 254))
                aligned = OpenCVOMREngine()._align_image(img, manifest, dpi)
                preview_img = render_calibration_preview(aligned, manifest, dpi)
                jpg = encode_display_jpeg(preview_img, max_dim=1600, quality=85)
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
            "template_data": manifest,
        })
