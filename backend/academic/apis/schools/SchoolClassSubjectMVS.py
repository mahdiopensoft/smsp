from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.choices.school_choices import normalize_stage_value
from academic.models.schools.SchoolClassSubject import SchoolClassSubject
from academic.serializers.schools.SchoolClassSubject import SchoolClassSubjectSerializer
from academic.services.schools.class_subject_service import ClassSubjectBulkError, bulk_save_class_subjects
from django.db.models import Q
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status
from academic.models.schools.SchoolSubject import SchoolSubject
from academic.models.universities.UniversitySubject import UniversitySubject as Subject
from academic.models.schools.SchoolClassTrack import SchoolClassTrack
from academic.models.schools.SchoolMarksSystem import SchoolMarksSystem


def _parse_bool_param(val):
    if val in (True, 'true', 'True', 1, '1'):
        return True
    if val in (False, 'false', 'False', 0, '0'):
        return False
    return None


class SchoolClassSubjectMVS(AllMVS):
    queryset = SchoolClassSubject.objects.select_related(
        'class_track__level',
        'class_track__track',
        'school_subject',
        'marks_system',
        'grading_system',
        'subject',
    ).all()
    serializer_class = SchoolClassSubjectSerializer
    select_serializer_fields = ['id', 'subject_name', 'name_ar', 'school_subject_name', 'subject_code']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull', 'disactive', 'restore'
    ]
    filterset_fields = {
        'is_active': ['exact'],
        'added_to_total': ['exact'],
        'optional': ['exact'],
        'is_core_subject': ['exact'],
        'control_id': ['exact'],
        'marks_system': ['exact'],
        'grading_system': ['exact'],
        'subject': ['exact'],
        'school_subject': ['exact'],
        'class_track': ['exact'],
        'class_track__level': ['exact'],
        'class_track__track': ['exact'],
        'class_track__level__stage': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()

        # Hierarchy filters
        stage_val = normalize_stage_value(
            self.request.query_params.get('stage')
            or self.request.query_params.get('stage_id')
            or self.request.query_params.get('phase')
        )
        if stage_val is not None:
            qs = qs.filter(class_track__level__stage=stage_val)

        level_id = self.request.query_params.get('level') or self.request.query_params.get('level_id')
        if level_id:
            qs = qs.filter(class_track__level_id=level_id)

        track_id = self.request.query_params.get('track') or self.request.query_params.get('track_id')
        if track_id:
            qs = qs.filter(class_track__track_id=track_id)

        class_track_id = (
            self.request.query_params.get('class_track')
            or self.request.query_params.get('class_track_id')
            or self.request.query_params.get('fk_class_track')
        )
        if class_track_id and str(class_track_id).strip().isdigit():
            qs = qs.filter(class_track_id=int(str(class_track_id).strip()))

        subject_id = (
            self.request.query_params.get('school_subject')
            or self.request.query_params.get('subject')
            or self.request.query_params.get('subject_id')
            or self.request.query_params.get('fk_subject')
        )
        if subject_id and str(subject_id).strip().isdigit():
            sid = int(str(subject_id).strip())
            qs = qs.filter(Q(school_subject_id=sid) | Q(subject_id=sid))

        control_id = self.request.query_params.get('control_id')
        if control_id and str(control_id).strip().isdigit():
            qs = qs.filter(control_id=int(str(control_id).strip()))

        ms_id = self.request.query_params.get('marks_system') or self.request.query_params.get('fk_marks_system')
        if ms_id and str(ms_id).strip().isdigit():
            qs = qs.filter(marks_system_id=int(str(ms_id).strip()))

        gs_id = self.request.query_params.get('grading_system')
        if gs_id and str(gs_id).strip().isdigit():
            qs = qs.filter(grading_system_id=int(str(gs_id).strip()))

        added_to_total = _parse_bool_param(self.request.query_params.get('added_to_total'))
        if added_to_total is not None:
            qs = qs.filter(added_to_total=added_to_total)

        optional = _parse_bool_param(self.request.query_params.get('optional'))
        if optional is not None:
            qs = qs.filter(optional=optional)

        is_core = _parse_bool_param(self.request.query_params.get('is_core_subject'))
        if is_core is not None:
            qs = qs.filter(is_core_subject=is_core)

        is_active = _parse_bool_param(
            self.request.query_params.get('is_active')
            if 'is_active' in self.request.query_params
            else self.request.query_params.get('active')
        )
        if is_active is not None:
            qs = qs.filter(is_active=is_active)

        # Search Query
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(school_subject__name_ar__icontains=search) |
                Q(school_subject__name_en__icontains=search) |
                Q(school_subject__subject_code__icontains=search) |
                Q(subject__name_ar__icontains=search) |
                Q(subject__name_en__icontains=search) |
                Q(class_track__level__name_ar__icontains=search) |
                Q(class_track__track__name_ar__icontains=search) |
                Q(note__icontains=search)
            )

        return qs.order_by('class_track__level__order', 'school_subject__subject_order', 'id')

    @action(detail=False, methods=['get'], url_path='matrix')
    def matrix(self, request):
        class_track_id = (
            request.query_params.get('class_track')
            or request.query_params.get('class_track_id')
            or request.query_params.get('fk_class_track')
        )
        if not class_track_id:
            return Response({'success': False, 'message': 'مسار الصف مطلوب'}, status=status.HTTP_400_BAD_REQUEST)

        # 1. جلب كافة المواد الدراسية النشطة
        school_subjects = list(SchoolSubject.objects.filter(is_deleted=False, is_active=True).order_by('subject_order', 'id'))
        if not school_subjects:
            school_subjects = list(Subject.objects.filter(is_deleted=False, is_active=True).order_by('subject_order', 'id'))

        # 2. جلب المواد المسندة لمسار الصف المحدد
        assigned_qs = SchoolClassSubject.objects.filter(class_track_id=class_track_id, is_deleted=False)
        assigned_map_school = {cs.school_subject_id: cs for cs in assigned_qs if cs.school_subject_id}
        assigned_map_common = {cs.subject_id: cs for cs in assigned_qs if cs.subject_id}

        # 3. جلب أنظمة الدرجات المدرسية لربط النظام المناسب تلقائياً إن وجد
        marks_systems = list(SchoolMarksSystem.objects.filter(is_deleted=False, is_active=True))

        matrix_rows = []
        for s in school_subjects:
            cs = assigned_map_school.get(s.id) or assigned_map_common.get(s.id)
            is_assigned = bool(cs)
            min_score = cs.min_score if cs else 49
            max_score = cs.max_score if cs else 100

            matched_ms_id = getattr(cs, 'marks_system_id', None) if cs else None
            if matched_ms_id is None and cs and min_score is not None and max_score is not None:
                for ms in marks_systems:
                    if ms.min_grade == min_score and ms.max_grade == max_score:
                        matched_ms_id = ms.id
                        break

            matrix_rows.append({
                'id': cs.id if cs else None,
                'school_subject_id': s.id,
                'subject_id': getattr(cs, 'subject_id', None),
                'subject_name': s.name_ar,
                'subject_code': getattr(s, 'subject_code', None) or '',
                'is_assigned': is_assigned,
                'marks_system_id': matched_ms_id,
                'grading_system_id': getattr(cs, 'grading_system_id', None) if cs else None,
                'min_score': min_score,
                'max_score': max_score,
                'added_to_total': cs.added_to_total if cs else True,
                'optional': cs.optional if cs else False,
                'is_core_subject': cs.is_core_subject if cs else False,
                'priority_weight': cs.priority_weight if cs else 1,
                'requires_double_entry': cs.requires_double_entry if cs else None,
                'marks_system_control_id': cs.marks_system_control_id if cs else None,
                'is_active': cs.is_active if cs else True,
                'note': cs.note or '' if cs else '',
            })

        return Response({
            'success': True,
            'data': matrix_rows
        }, status=status.HTTP_200_OK)

    @action(detail=False, methods=['post'], url_path='bulk-save')
    def bulk_save(self, request):
        class_track_id = (
            request.data.get('class_track_id')
            or request.data.get('class_track')
            or request.data.get('fk_class_track')
        )
        items = request.data.get('items', [])

        if not class_track_id or not str(class_track_id).strip().isdigit():
            return Response(
                {'success': False, 'message': 'مسار الصف مطلوب'},
                status=status.HTTP_400_BAD_REQUEST
            )

        class_track = SchoolClassTrack.objects.filter(id=int(str(class_track_id).strip()), is_deleted=False).first()
        if not class_track:
            return Response(
                {'success': False, 'message': 'مسار الصف المحدد غير موجود'},
                status=status.HTTP_404_NOT_FOUND
            )

        try:
            bulk_save_class_subjects(class_track, items)
        except ClassSubjectBulkError as exc:
            return Response({'success': False, 'message': exc.message}, status=exc.status_code)

        return Response({
            'success': True,
            'message': 'تم حفظ مواد مسار الصف بنجاح'
        }, status=status.HTTP_200_OK)

ClassSubjectMVS = SchoolClassSubjectMVS
