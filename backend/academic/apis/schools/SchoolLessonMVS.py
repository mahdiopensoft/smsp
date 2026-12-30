from OpenSoftCoreV41.utils.helpers.exceptions.response_handler import ResponseHandler
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.choices.school_choices import normalize_stage_value
from academic.models.schools.SchoolLesson import SchoolLesson
from academic.serializers.schools.SchoolLesson import SchoolLessonSerializer, get_next_lesson_order
from django.db.models import Q
from rest_framework.decorators import action

class SchoolLessonMVS(AllMVS):
    queryset = SchoolLesson.objects.select_related(
        'unit',
        'school_subject',
        'unit__semester',
        'unit__school_subject',
        'unit__class_subject__school_subject',
        'unit__class_subject__class_track__level',
        'unit__class_subject__class_track__track',
    ).all()
    serializer_class = SchoolLessonSerializer
    fields_4_search = ['name_ar', 'name_en', 'unit__name_ar', 'unit__semester__name_ar', 'school_subject__name_ar']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'disactive', 'restore'
    ]
    filterset_fields = {
        'is_active': ['exact'],
        'unit': ['exact'],
        'school_subject': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()

        stage_val = normalize_stage_value(self.request.query_params.get('stage') or self.request.query_params.get('stage_id'))
        if stage_val is not None:
            qs = qs.filter(unit__class_subject__class_track__level__stage=stage_val)

        class_track_id = self.request.query_params.get('class_track') or self.request.query_params.get('class_track_id')
        if class_track_id:
            qs = qs.filter(unit__class_subject__class_track_id=class_track_id)

        semester_id = self.request.query_params.get('semester') or self.request.query_params.get('semester_id')
        if semester_id:
            qs = qs.filter(Q(unit__semester_id=semester_id) | Q(unit__semester__isnull=True))

        unit_id = self.request.query_params.get('unit') or self.request.query_params.get('unit_id')
        if unit_id:
            qs = qs.filter(unit_id=unit_id)

        subject_id = self.request.query_params.get('school_subject') or self.request.query_params.get('subject') or self.request.query_params.get('subject_id')
        if subject_id:
            qs = qs.filter(
                Q(school_subject_id=subject_id) |
                Q(unit__school_subject_id=subject_id) |
                Q(unit__class_subject__school_subject_id=subject_id)
            )

        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(name_ar__icontains=search) |
                Q(name_en__icontains=search)
            )

        return qs.order_by('unit_id', 'order', 'id').distinct()

    @action(detail=False, methods=['get'], url_path='next-order')
    def next_order(self, request):
        """Return the next available lesson order within the specified unit."""
        raw_unit = request.query_params.get('unit') or request.query_params.get('unit_id')
        unit_id = int(str(raw_unit).strip()) if raw_unit and str(raw_unit).strip().isdigit() else None
        return ResponseHandler.success(data={"next_order": get_next_lesson_order(unit_id)})
