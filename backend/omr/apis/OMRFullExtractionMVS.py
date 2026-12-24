from OpenSoftCoreV41.utils.helpers.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response

from exams.models.Exam import Exam
from omr.models.OMRSheetResult import OMRSheetResult
from omr.serializers.OMRSheetResult import OMRSheetResultSerializer
from omr.services import batch_service


class OMRFullExtractionMVS(AllMVS):
    """
    Dedicated ModelViewSet for OMR Full Live Pipeline Extraction.
    Endpoint: /api/omr/omr-extraction/
    Delegates uploaded documents to the real atomic OMR batch pipeline.
    """

    queryset = OMRSheetResult.objects.filter(is_deleted=False).prefetch_related('questions')
    serializer_class = OMRSheetResultSerializer
    enable_actions = ['all', 'select', 'list', 'second_list', 'retrieve', 'filter', 'filter_paginate']

    @action(detail=False, methods=['post'], url_path='upload-and-extract')
    def upload_and_extract(self, request):
        """
        Processes document upload through the real atomic OMR pipeline.
        Rejects missing files/exams explicitly — never returns simulated results.
        """
        uploaded_file = request.FILES.get('file')
        if not uploaded_file:
            raise ValidationException(message="يجب رفع ملف الصورة أو الوثيقة (file).")

        exam_id = request.data.get('exam_id') or request.data.get('exam')
        if exam_id is None or not str(exam_id).strip().isdigit():
            raise ValidationException(message="معرّف الاختبار (exam_id) مطلوب ويجب أن يكون رقماً صحيحاً.")

        exam_obj = Exam.objects.filter(id=int(exam_id), is_deleted=False).first()
        if not exam_obj:
            raise ResourceNotFoundException(resource_name="الاختبار", identifier=int(exam_id))

        dpi_raw = request.data.get('dpi', 300)
        try:
            dpi = int(dpi_raw)
            if dpi < 72 or dpi > 1200:
                raise ValueError("dpi out of range")
        except (ValueError, TypeError):
            raise ValidationException(message="قيمة الدقة (dpi) غير صالحة (المسموح بين 72 و 1200).")

        want_annotated = str(request.data.get('render_annotated', 'false')).strip().lower() in ('true', '1', 'yes')
        payload = batch_service.process_batch_uploads(
            uploaded_files=[uploaded_file],
            exam_obj=exam_obj,
            template_id=request.data.get('template_id', 'AUTO'),
            dpi=dpi,
            batch_title=request.data.get('title') or uploaded_file.name,
            request_user=request.user,
            request=request,
            render_annotated=want_annotated,
            progress_token=request.data.get('progress_token'),
        )
        http_code = payload.pop('http_status', status.HTTP_200_OK)
        return Response(payload, status=http_code)
