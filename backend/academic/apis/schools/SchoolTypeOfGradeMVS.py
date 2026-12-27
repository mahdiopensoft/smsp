from django.db.models import Q
from django.http import HttpResponse
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS

from academic.models.schools.SchoolTypeOfGrade import SchoolTypeOfGrade
from academic.serializers.schools.SchoolTypeOfGrade import SchoolTypeOfGradeSerializer
from academic.services.schools.marks_system_service import (
    MarksDistributionValidationError,
    build_type_of_grades_template_xlsx,
    import_type_of_grades_from_excel,
)


class SchoolTypeOfGradeMVS(AllMVS):
    queryset = SchoolTypeOfGrade.objects.all()
    serializer_class = SchoolTypeOfGradeSerializer
    select_serializer_fields = ['id', 'name_ar', 'code', 'category', 'category_display']
    fields_4_search = ['name_ar', 'name_en', 'code', 'description']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update',
        'sync-import', 'sync-export', 'sync-push', 'sync-pull', 'disactive', 'restore'
    ]
    filterset_fields = {
        'category': ['exact'],
        'is_active': ['exact'],
        'code': ['exact', 'icontains'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        category = self.request.query_params.get('category')
        if category and str(category).strip().isdigit():
            qs = qs.filter(category=int(str(category).strip()))

        is_active = self.request.query_params.get('is_active')
        if is_active in (True, 'true', 'True', 1, '1'):
            qs = qs.filter(is_active=True)
        elif is_active in (False, 'false', 'False', 0, '0'):
            qs = qs.filter(is_active=False)

        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(name_ar__icontains=search)
                | Q(name_en__icontains=search)
                | Q(code__icontains=search)
                | Q(description__icontains=search)
            )
        return qs.order_by('order', 'id')

    @action(detail=False, methods=['get'], url_path='template')
    def download_template(self, request):
        content = build_type_of_grades_template_xlsx()
        response = HttpResponse(
            content,
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        response['Content-Disposition'] = 'attachment; filename="exam_types_import_template.xlsx"'
        return response

    @action(detail=False, methods=['post'], url_path='import')
    def import_excel(self, request):
        excel_file = request.FILES.get('file')
        try:
            stats = import_type_of_grades_from_excel(excel_file)
        except MarksDistributionValidationError as exc:
            return Response(
                {'success': False, 'message': exc.message, 'details': exc.details},
                status=status.HTTP_400_BAD_REQUEST,
            )

        has_failures = stats['errors_count'] > 0
        if stats['successful_count'] == 0 and has_failures:
            return Response(
                {
                    'success': False,
                    'message': f"تعذر استيراد جميع الصفوف ({stats['errors_count']} خطأ).",
                    'data': stats,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        msg = (
            f"تمت معالجة {stats['total_processed']} سجل: نجح {stats['successful_count']} "
            f"(جديد: {stats['created_count']}، محدّث: {stats['updated_count']})"
            + (f" وفشل {stats['errors_count']}." if has_failures else " بنجاح.")
        )
        http_status = status.HTTP_207_MULTI_STATUS if has_failures else status.HTTP_200_OK
        return Response({'success': not has_failures, 'partial': has_failures, 'message': msg, 'data': stats}, status=http_status)
