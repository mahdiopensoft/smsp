from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.schools.SchoolLearningOutcome import SchoolLearningOutcome
from academic.serializers.schools.SchoolLearningOutcome import SchoolLearningOutcomeSerializer
from django.db.models import Q

class SchoolLearningOutcomeMVS(AllMVS):
    queryset = SchoolLearningOutcome.objects.select_related(
        'unit', 'unit__class_subject__subject', 'lesson', 'school_subject'
    ).all()
    serializer_class = SchoolLearningOutcomeSerializer
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update'
    ]
    filterset_fields = {
        'is_active': ['exact'],
        'unit': ['exact'],
        'lesson': ['exact'],
        'school_subject': ['exact'],
        'scope_type': ['exact'],
        'target_group': ['exact'],
        'is_suitable_for_deaf_mute': ['exact'],
        'code': ['exact', 'icontains'],
    }

    def get_queryset(self):
        qs = super().get_queryset()

        unit_id = self.request.query_params.get('unit') or self.request.query_params.get('unit_id')
        lesson_id = self.request.query_params.get('lesson') or self.request.query_params.get('lesson_id')
        include_unit_objectives = str(self.request.query_params.get('include_unit_objectives', '')).lower() in ('1', 'true', 'yes')

        if lesson_id and include_unit_objectives:
            # Return BOTH objectives linked directly to this lesson AND unit-level objectives of its parent unit!
            if unit_id:
                qs = qs.filter(Q(lesson_id=lesson_id) | Q(unit_id=unit_id, lesson__isnull=True))
            else:
                from academic.models.schools.SchoolLesson import SchoolLesson
                les = SchoolLesson.objects.filter(id=lesson_id).first()
                if les and les.unit_id:
                    qs = qs.filter(Q(lesson_id=lesson_id) | Q(unit_id=les.unit_id, lesson__isnull=True))
                else:
                    qs = qs.filter(lesson_id=lesson_id)
        else:
            if unit_id:
                qs = qs.filter(unit_id=unit_id)
            if lesson_id:
                qs = qs.filter(lesson_id=lesson_id)

        subject_id = self.request.query_params.get('school_subject') or self.request.query_params.get('subject') or self.request.query_params.get('subject_id')
        if subject_id:
            qs = qs.filter(
                Q(school_subject_id=subject_id)
                | Q(unit__school_subject_id=subject_id)
                | Q(unit__class_subject__subject_id=subject_id)
            )

        scope_type = self.request.query_params.get('scope_type')
        if scope_type in ('unit', 'lesson'):
            qs = qs.filter(scope_type=scope_type)

        target_group = self.request.query_params.get('target_group')
        if target_group and target_group != 'all':
            qs = qs.filter(target_group=target_group)

        deaf_only = self.request.query_params.get('is_suitable_for_deaf_mute')
        if deaf_only is not None and str(deaf_only).lower() in ('1', 'true', 'yes'):
            qs = qs.filter(is_suitable_for_deaf_mute=True)
        elif deaf_only is not None and str(deaf_only).lower() in ('0', 'false', 'no'):
            qs = qs.filter(is_suitable_for_deaf_mute=False)

        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(code__icontains=search) |
                Q(description__icontains=search)
            )

        return qs.order_by('scope_type', 'order', 'id').distinct()
