from OpenSoftCoreV41.utils.helpers.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from rest_framework.decorators import action
from rest_framework.response import Response

from exams.models.ExamVersion import ExamVersion
from omr.models.OMRSheetResult import OMRSheetResult
from omr.serializers.OMRSheetResult import OMRSheetResultSerializer


def _fetch_real_answer_key(exam_id_raw, version_code: str):
    if exam_id_raw is None or not str(exam_id_raw).strip().isdigit():
        raise ValidationException(message="معرّف الاختبار (examId) مطلوب ويجب أن يكون رقماً صحيحاً.")
    exam_id = int(exam_id_raw)
    clean_code = str(version_code or 'A').strip()

    version = ExamVersion.objects.filter(
        exam_id=exam_id,
        versionCode=clean_code,
        is_deleted=False,
    ).prefetch_related('question_orders__question__options').first()

    if not version:
        raise ResourceNotFoundException(
            resource_name="نموذج الاختبار",
            identifier=f"{exam_id}/{clean_code}",
        )

    key_map, _ = version.get_answer_key_and_weights()
    int_key_map = {int(k): v for k, v in key_map.items()}
    if not int_key_map:
        raise ValidationException(
            message=f"نموذج الاختبار ({clean_code}) لا يحتوي على مفتاح إجابة مسجّل في قاعدة البيانات."
        )
    return int_key_map, version.versionCode


class OMRScannerLabMVS(AllMVS):
    """
    Dedicated ModelViewSet for Interactive OMR Scanner Lab.
    Endpoint: /api/omr/omr-scanner/
    Used by: OMRScannerLabView.vue
    """

    queryset = OMRSheetResult.objects.filter(is_deleted=False).prefetch_related('questions')
    serializer_class = OMRSheetResultSerializer
    enable_actions = ['all', 'select', 'list', 'second_list', 'retrieve', 'filter', 'filter_paginate']

    @action(detail=False, methods=['get'], url_path='answer-key')
    def get_answer_key(self, request):
        """
        Returns the real DB answer key for a given exam and model version.
        Never fabricates a fallback answer key.
        """
        exam_id = request.query_params.get('examId') or request.query_params.get('exam')
        version_code = request.query_params.get('versionCode', 'A')
        int_key_map, resolved_code = _fetch_real_answer_key(exam_id, version_code)
        return Response({
            "success": True,
            "versionCode": resolved_code,
            "totalQuestions": len(int_key_map),
            "answerKey": int_key_map,
        })

    @action(detail=False, methods=['post'], url_path='scan-sheet')
    def scan_sheet(self, request):
        """
        Grades a structured bubbles payload against a real answer key
        (either explicitly provided or fetched from ExamVersion in DB).
        """
        bubbles = request.data.get('bubbles')
        if not isinstance(bubbles, dict):
            raise ValidationException(message="بيانات التظليل (bubbles) يجب أن تكون كائناً (JSON object).")

        exam_id = request.data.get('examId') or request.data.get('exam')
        version_code = request.data.get('versionCode', 'A')
        answer_key = request.data.get('answerKey')

        if not answer_key:
            if not exam_id:
                raise ValidationException(
                    message="مفتاح الإجابة (answerKey) أو معرّف الاختبار (examId) مطلوب للتصحيح."
                )
            answer_key, version_code = _fetch_real_answer_key(exam_id, version_code)
        elif not isinstance(answer_key, dict):
            raise ValidationException(message="مفتاح الإجابة (answerKey) يجب أن يكون كائناً (JSON object).")

        try:
            normalized_key = {int(k): v for k, v in answer_key.items()}
        except (ValueError, TypeError):
            raise ValidationException(message="مفاتيح الأسئلة داخل (answerKey) يجب أن تكون أرقاماً صحيحة.")

        if not normalized_key:
            raise ValidationException(message="مفتاح الإجابة فارغ ولا يمكن احتساب الدرجة.")

        question_numbers = sorted(normalized_key.keys())
        total_q = len(question_numbers)
        correct_count = 0
        wrong_count = 0
        unanswered_count = 0
        details = []

        for q_num in question_numbers:
            q_str = str(q_num)
            marked = bubbles.get(q_str) if q_str in bubbles else bubbles.get(q_num)
            expected = normalized_key[q_num]

            is_correct = False
            if marked:
                if str(marked).strip().upper() == str(expected).strip().upper():
                    correct_count += 1
                    is_correct = True
                else:
                    wrong_count += 1
            else:
                unanswered_count += 1

            details.append({
                "question_number": q_num,
                "marked": marked or '-',
                "expected": expected,
                "is_correct": is_correct,
            })

        percentage = round((correct_count / total_q) * 100, 2)
        return Response({
            "success": True,
            "source": "structured_bubbles",
            "versionCode": version_code,
            "totalQuestions": total_q,
            "correctAnswers": correct_count,
            "wrongAnswers": wrong_count,
            "unanswered": unanswered_count,
            "score": correct_count,
            "maxScore": total_q,
            "percentage": percentage,
            "passed": percentage >= 50.0,
            "details": details,
        })
