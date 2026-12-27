from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from exams.models.ExamSchedule import ExamSchedule
from exams.serializers.ExamSchedule import ExamScheduleSerializer


class ExamScheduleMVS(AllMVS):
    queryset = ExamSchedule.objects.select_related(
        'academic_year',
        'school_exam_period',
        'class_subject',
        'school_subject',
    ).all()
    serializer_class = ExamScheduleSerializer
    select_serializer_fields = ['id', 'name', 'date', 'exam_date_label']
    enable_actions = ['all', 'select', 'list', 'second_list', 'filter', 'filter_paginate', 'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull', 'disactive', 'restore']
    filterset_fields = {
        'isActive': ['exact'],
        'academic_year': ['exact'],
        'school_exam_period': ['exact'],
        'class_subject': ['exact'],
        'school_subject': ['exact'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(name__icontains=search) |
                Q(exam_date_label__icontains=search) |
                Q(school_subject__name_ar__icontains=search)
            )
        return qs.order_by('-academic_year_id', 'date', 'id')
