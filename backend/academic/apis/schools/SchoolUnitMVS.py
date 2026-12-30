from OpenSoftCoreV41.utils.helpers.exceptions.response_handler import ResponseHandler
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.choices.school_choices import normalize_stage_value
from academic.models.schools.SchoolUnit import SchoolUnit
from academic.serializers.schools.SchoolUnit import SchoolUnitSerializer, _resolve_class_subject, get_next_unit_order
from django.db.models import Q
from rest_framework.decorators import action

class SchoolUnitMVS(AllMVS):
    queryset = SchoolUnit.objects.select_related(
        'school_subject',
        'class_subject__school_subject',
        'class_subject__subject',
        'class_subject__class_track__level',
        'class_subject__class_track__track',
        'semester',
    ).all()
    serializer_class = SchoolUnitSerializer
    fields_4_search = ['name_ar', 'name_en', 'school_subject__name_ar']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'disactive', 'restore'
    ]
    filterset_fields = {
        'is_active': ['exact'],
        'class_subject': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()

        stage_val = normalize_stage_value(self.request.query_params.get('stage') or self.request.query_params.get('stage_id'))
        if stage_val is not None:
            qs = qs.filter(class_subject__class_track__level__stage=stage_val)

        subject_id = self.request.query_params.get('school_subject') or self.request.query_params.get('subject') or self.request.query_params.get('subject_id')
        if subject_id:
            qs = qs.filter(
                Q(school_subject_id=subject_id) |
                Q(class_subject__school_subject_id=subject_id) |
                Q(class_subject__subject_id=subject_id)
            )

        class_subject_id = self.request.query_params.get('class_subject') or self.request.query_params.get('class_subject_id')
        if class_subject_id:
            qs = qs.filter(class_subject_id=class_subject_id)

        class_track_id = self.request.query_params.get('class_track') or self.request.query_params.get('class_track_id')
        if class_track_id:
            qs = qs.filter(
                Q(class_subject__class_track_id=class_track_id) |
                Q(class_subject__isnull=True, school_subject__class_subjects__class_track_id=class_track_id)
            )

        semester_id = self.request.query_params.get('semester') or self.request.query_params.get('semester_id')
        if semester_id:
            qs = qs.filter(Q(semester_id=semester_id) | Q(semester__isnull=True))

        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(name_ar__icontains=search) |
                Q(name_en__icontains=search)
            )

        return qs.order_by('order', 'id').distinct()

    @action(detail=False, methods=['get'], url_path='next-order')
    def next_order(self, request):
        """Return the next available unit order scoped by (class_subject, semester)."""
        def _int_param(*names):
            for k in names:
                v = request.query_params.get(k)
                if v and str(v).strip().isdigit():
                    return int(str(v).strip())
            return None

        cs_id = _int_param('class_subject', 'class_subject_id')
        if not cs_id:
            ct_id = _int_param('class_track', 'class_track_id')
            subj_id = _int_param('school_subject', 'subject', 'subject_id')
            if ct_id and subj_id:
                cs = _resolve_class_subject(ct_id, subj_id)
                cs_id = cs.id if cs else None
        sem_id = _int_param('semester', 'semester_id')
        return ResponseHandler.success(data={"next_order": get_next_unit_order(class_subject_id=cs_id, semester_id=sem_id)})
