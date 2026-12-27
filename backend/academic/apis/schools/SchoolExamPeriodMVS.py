from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.choices.school_choices import EXAM_PERIOD_ENGLISH_LABELS, ExamPeriodChoice
from academic.models.common.AcademicYear import AcademicYear
from academic.models.schools.SchoolExamPeriod import SchoolExamPeriod
from academic.serializers.schools.SchoolExamPeriod import SchoolExamPeriodSerializer
from django.db.models import Q


def _match_period_values(search_text):
    q = str(search_text or '').strip().lower()
    if not q:
        return []
    matched = []
    for item in ExamPeriodChoice:
        ar_label = str(item.label).lower()
        en_label = EXAM_PERIOD_ENGLISH_LABELS.get(item.value, '').lower()
        if q in ar_label or q in en_label or q == str(item.value):
            matched.append(item.value)
    return matched


class SchoolExamPeriodMVS(AllMVS):
    queryset = SchoolExamPeriod.objects.select_related('academic_year').all()
    serializer_class = SchoolExamPeriodSerializer
    select_serializer_fields = ['id', 'period', 'period_display', 'name_ar']
    fields_4_search = ['period']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update',
        'sync-import', 'sync-export', 'sync-push', 'sync-pull', 'disactive', 'restore'
    ]
    filterset_fields = {
        'period': ['exact'],
        'academic_year': ['exact'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params

        academic_year = params.get('academic_year') or params.get('fk_year')
        all_years = str(params.get('all_years', '')).strip().lower() in ('1', 'true', 'yes')
        is_list_action = getattr(self, 'action', None) in (
            'list', 'all', 'select', 'second_list', 'filter', 'filter_paginate', None,
        )

        if academic_year:
            qs = qs.filter(Q(academic_year_id=academic_year) | Q(academic_year__isnull=True))
        elif is_list_action and not all_years:
            current_year = AcademicYear.objects.filter(is_current=True, is_deleted=False).first()
            if current_year:
                qs = qs.filter(Q(academic_year_id=current_year.id) | Q(academic_year__isnull=True))

        search = params.get('search')
        if search:
            matched_periods = _match_period_values(search)
            if matched_periods:
                qs = qs.filter(period__in=matched_periods)
            else:
                qs = qs.none()

        return qs.order_by('period', 'id')
