from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.response import Response
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS

from academic.models.schools.SchoolMarksSystem import SchoolMarksSystem
from academic.models.schools.SchoolMarksDistributionPlan import SchoolMarksDistributionPlan
from academic.serializers.schools.SchoolMarksDistributionPlan import SchoolMarksDistributionPlanSerializer
from academic.services.schools.marks_system_service import (
    MarksDistributionValidationError,
    save_distribution_plans,
)


class SchoolMarksDistributionPlanMVS(AllMVS):
    queryset = SchoolMarksDistributionPlan.objects.select_related(
        'fk_marks_system', 'fk_type_of_grade'
    ).all()
    serializer_class = SchoolMarksDistributionPlanSerializer
    select_serializer_fields = ['id', 'fk_marks_system', 'fk_type_of_grade', 'grade', 'fail_grade', 'code', 'order']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update',
        'sync-import', 'sync-export', 'sync-push', 'sync-pull', 'disactive', 'restore'
    ]
    filterset_fields = {
        'fk_marks_system': ['exact'],
        'fk_type_of_grade': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        ms_id = self.request.query_params.get('fk_marks_system') or self.request.query_params.get('marks_system')
        if ms_id and str(ms_id).strip().isdigit():
            qs = qs.filter(fk_marks_system_id=int(str(ms_id).strip()))
        return qs.order_by('order', 'id')

    def create(self, request, *args, **kwargs):
        data = request.data
        fk_marks_system = data.get('fk_marks_system') or data.get('marks_system')
        type_of_grade_list = data.get('type_of_grade_list')

        # If not a bulk payload, fallback to standard single create
        if type_of_grade_list is None:
            return super().create(request, *args, **kwargs)

        if not fk_marks_system or not str(fk_marks_system).strip().isdigit():
            return Response(
                {'success': False, 'message': 'معرّف نظام الدرجات مطلوب.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        marks_system = SchoolMarksSystem.objects.filter(
            id=int(str(fk_marks_system).strip()), is_deleted=False
        ).first()
        if not marks_system:
            return Response(
                {'success': False, 'message': 'نظام الدرجات المحدد غير موجود.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            saved = save_distribution_plans(marks_system, type_of_grade_list)
        except MarksDistributionValidationError as exc:
            return Response(
                {'success': False, 'message': exc.message, 'details': exc.details},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except DjangoValidationError as exc:
            msg = '; '.join(exc.messages) if hasattr(exc, 'messages') else str(exc)
            return Response(
                {'success': False, 'message': msg, 'details': getattr(exc, 'message_dict', {})},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = self.get_serializer(saved, many=True)
        return Response(
            {
                'success': True,
                'message': 'تم حفظ خطة توزيع الدرجات بنجاح.',
                'data': serializer.data,
            },
            status=status.HTTP_200_OK,
        )
