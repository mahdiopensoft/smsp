from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from exams.models.ExamVersion import ExamVersion
from exams.serializers.ExamVersion import ExamVersionSerializer


class ExamVersionMVS(AllMVS):
    queryset = ExamVersion.objects.filter(is_deleted=False).order_by('sequence_order', 'versionCode', 'id')
    serializer_class = ExamVersionSerializer
    enable_actions = ['all', 'select', 'list', 'second_list', 'filter', 'filter_paginate', 'create', 'update', 'destroy', 'retrieve', 'disactive', 'restore']
    filterset_fields = {
        'exam': ['exact'],
        'key_status': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset().filter(is_deleted=False)
        exam_id = self.request.query_params.get('exam') or self.request.query_params.get('exam_id')
        if exam_id and str(exam_id).strip() != 'all':
            raw = str(exam_id).strip()
            if not raw.isdigit():
                return qs.none()
            qs = qs.filter(exam_id=int(raw))
        return qs.order_by('sequence_order', 'versionCode', 'id')
