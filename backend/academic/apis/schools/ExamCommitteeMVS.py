from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.schools.ExamCommittee import ExamCommittee
from academic.serializers.schools.ExamCommittee import ExamCommitteeSerializer


class ExamCommitteeMVS(AllMVS):
    queryset = ExamCommittee.objects.select_related('exam_center', 'academic_year').all()
    serializer_class = ExamCommitteeSerializer
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull', 'disactive', 'restore'
    ]
    filterset_fields = {
        'exam_center': ['exact'],
        'academic_year': ['exact'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        center_id = self.request.query_params.get('exam_center') or self.request.query_params.get('exam_center_id')
        if center_id:
            qs = qs.filter(exam_center_id=center_id)
        year_id = self.request.query_params.get('academic_year') or self.request.query_params.get('year')
        if year_id:
            qs = qs.filter(academic_year_id=year_id)
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(exam_center__name_ar__icontains=search))
        return qs.order_by('exam_center', 'name', 'id')
