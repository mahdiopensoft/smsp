from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from django.db.models import Q

from exams.models.Exam import Exam
from exams.serializers.Exam import ExamSerializer
from omr.services.exam_linking_filters import apply_hierarchy_filters, apply_subject_filter


class ExamMVS(AllMVS):
    queryset = Exam.objects.select_related('subject', 'school_subject', 'class_subject', 'year', 'examSchedule', 'examGenerationSetting').all().distinct()
    serializer_class = ExamSerializer
    enable_actions = ['all', 'select', 'list', 'second_list', 'filter', 'filter_paginate', 'create', 'update', 'destroy', 'retrieve', 'disactive', 'restore']
    filterset_fields = {
        'year': ['exact'],
        'institution_type': ['exact'],
        'examSchedule': ['exact'],
        'is_approved': ['exact'],
        'country': ['exact'],
        'governorate': ['exact'],
        'directorate': ['exact'],
        'region': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        qp = self.request.query_params

        is_approved_param = qp.get('is_approved')
        if is_approved_param is not None and str(is_approved_param).strip() != '':
            val_str = str(is_approved_param).strip().lower()
            if val_str in ('true', '1', 'yes'):
                qs = qs.filter(is_approved=True)
            elif val_str in ('false', '0', 'no'):
                qs = qs.filter(is_approved=False)

        inst_type = (qp.get('institution_type') or '').strip().lower()
        if inst_type and inst_type != 'all':
            qs = qs.filter(institution_type=inst_type)

        # Reuse shared subject/hierarchy helpers (prevents SchoolClassSubject.id collision & track leakage)
        norm_qp = {
            'stage': qp.get('stage') or qp.get('stage_id'),
            'class_track': qp.get('class_track') or qp.get('class_track_id'),
            'level': qp.get('level') or qp.get('level_id'),
            'track': qp.get('track') or qp.get('track_id') or qp.get('branch'),
            'college': qp.get('college') or qp.get('fk_college'),
            'department': qp.get('department') or qp.get('fk_department') or qp.get('section'),
            'semester_subject': qp.get('semester_subject') or qp.get('fk_semester_subject'),
        }
        subject_id = (
            qp.get('school_subject')
            or qp.get('subject')
            or qp.get('subject_id')
            or qp.get('institute_subject')
        )
        if inst_type == 'institute':
            norm_qp.update({
                'institute_field': qp.get('field') or qp.get('institute_field'),
                'institute_education_system': qp.get('education_system') or qp.get('institute_education_system'),
                'institute_specialization': qp.get('specialization') or qp.get('institute_specialization'),
                'institute_subject': subject_id,
            })
        else:
            norm_qp['specialization'] = qp.get('specialization') or qp.get('fk_specialization')
            if subject_id and str(subject_id).strip() != 'all':
                qs = apply_subject_filter(qs, subject_id, inst_type or None)

        qs = apply_hierarchy_filters(qs, norm_qp)

        year_id = qp.get('year') or qp.get('year_id')
        if year_id:
            qs = qs.filter(year_id=year_id)

        search = (qp.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(title__icontains=search) |
                Q(uniqueCode__icontains=search) |
                Q(school_subject__name_ar__icontains=search) |
                Q(subject__name_ar__icontains=search)
            )

        return qs.order_by('-id').distinct()
