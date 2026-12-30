from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.choices.school_choices import normalize_stage_value
from academic.models.common.Student import Student
from academic.models.schools.StudentSeatAssignment import StudentSeatAssignment
from academic.serializers.common.Student import StudentSerializer
from academic.utils.organization_helpers import (
    filter_students_by_institution_type,
    resolve_gov_and_dir_ids,
)
from django.db.models import Prefetch, Q
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response
from academic.services.common.student_duplication_service import (
    build_duplicate_warning_payload,
    find_duplicate_students_in_organization,
    validate_student_triple_identity,
)
from academic.services.schools.student_approval_service import (
    approve_student_record,
    apply_student_quick_update,
    serialize_student_approval_detail,
)

class StudentMVS(AllMVS):
    queryset = Student.objects.select_related(
        'country', 'nationality', 'registration_date', 'governorate', 'directorate', 'directorate__fk_governorate',
        'organization', 'organization__fk_parent_organization', 'organization__fk_governorate', 'organization__fk_directorate',
        'exam_center', 'user', 'guardian',
        'class_track', 'class_track__level', 'class_track__track',
        'university_college', 'university_department', 'university_specialization', 'university_level',
        'institute_field', 'institute_education_system', 'institute_specialization', 'institute_level'
    ).prefetch_related(
        Prefetch(
            'seat_assignments',
            queryset=StudentSeatAssignment.objects.filter(is_deleted=False).select_related('committee').order_by('-academic_year_id', 'is_retake', '-exam_round', '-id'),
            to_attr='prefetched_seat_assignments',
        ),
    ).all()
    serializer_class = StudentSerializer
    fields_4_search = [
        'name_ar', 'name_en', 'academic_number', 'student_id',
        'parent_name', 'phone_number', 'organization__name_ar',
        'university_specialization__name_ar', 'institute_specialization__name_ar',
    ]
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull', 'disactive', 'restore'
    ]
    filterset_fields = {
        'is_active': ['exact'],
        'gender': ['exact'],
        'organization': ['exact'],
        'exam_center': ['exact'],
        'country': ['exact'],
        'governorate': ['exact'],
        'directorate': ['exact'],
        'control_id': ['exact'],
        'ex_id': ['exact'],
        'guardian': ['exact'],
        'class_track': ['exact'],
        'university_college': ['exact'],
        'university_department': ['exact'],
        'university_specialization': ['exact'],
        'university_level': ['exact'],
        'institute_field': ['exact'],
        'institute_education_system': ['exact'],
        'institute_specialization': ['exact'],
        'institute_level': ['exact'],
        'academic_number': ['exact', 'icontains'],
        'phone_number': ['exact', 'icontains'],
    }

    def get_queryset(self):
        qs = super().get_queryset()

        # Institution Type filter
        inst_type = self.request.query_params.get('institution_type')
        if inst_type and inst_type != 'all':
            qs = filter_students_by_institution_type(qs, inst_type)

        # Organization filter
        org_id = self.request.query_params.get('organization') or self.request.query_params.get('organization_id')
        if org_id:
            qs = qs.filter(organization_id=org_id)

        # Exam Center filter
        center_id = self.request.query_params.get('exam_center') or self.request.query_params.get('exam_center_id')
        if center_id:
            qs = qs.filter(Q(exam_center_id=center_id) | Q(seat_assignments__exam_center_id=center_id, seat_assignments__is_deleted=False)).distinct()

        # Gender filter
        gender = self.request.query_params.get('gender')
        if gender:
            qs = qs.filter(gender=gender)

        # Country filter
        country_id = self.request.query_params.get('country') or self.request.query_params.get('country_id')
        if country_id:
            qs = qs.filter(country_id=country_id)

        # Governorate filter
        gov_id = self.request.query_params.get('governorate') or self.request.query_params.get('governorate_id')
        if gov_id:
            resolved = resolve_gov_and_dir_ids(gov_ids=[gov_id])
            g_orgs, g_geos = resolved['gov_org_ids'], resolved['gov_geo_ids']
            qs = qs.filter(
                Q(governorate_id__in=g_geos) |
                Q(directorate__fk_governorate_id__in=g_geos) |
                Q(organization__fk_governorate_id__in=g_geos) |
                Q(organization__fk_parent_organization__fk_parent_organization_id__in=g_orgs)
            )

        # Directorate filter
        directorate_id = self.request.query_params.get('directorate') or self.request.query_params.get('directorate_id')
        if directorate_id:
            resolved = resolve_gov_and_dir_ids(dir_ids=[directorate_id])
            d_orgs, d_geos = resolved['dir_org_ids'], resolved['dir_geo_ids']
            qs = qs.filter(
                Q(directorate_id__in=d_geos) |
                Q(organization__fk_directorate_id__in=d_geos) |
                Q(organization__fk_parent_organization_id__in=d_orgs)
            )

        # ── School Filters ──
        class_track_id = self.request.query_params.get('class_track') or self.request.query_params.get('class_track_id')
        if class_track_id:
            qs = qs.filter(class_track_id=class_track_id)

        stage_val = normalize_stage_value(self.request.query_params.get('stage') or self.request.query_params.get('stage_id'))
        if stage_val is not None:
            qs = qs.filter(class_track__level__stage=stage_val)

        # ── University Filters ──
        college_id = self.request.query_params.get('college') or self.request.query_params.get('university_college')
        if college_id:
            qs = qs.filter(university_college_id=college_id)

        dept_id = self.request.query_params.get('department') or self.request.query_params.get('university_department')
        if dept_id:
            qs = qs.filter(university_department_id=dept_id)

        spec_id = self.request.query_params.get('specialization') or self.request.query_params.get('university_specialization')
        if spec_id:
            qs = qs.filter(university_specialization_id=spec_id)

        univ_level_id = self.request.query_params.get('educational_level') or self.request.query_params.get('university_level')
        if univ_level_id:
            qs = qs.filter(university_level_id=univ_level_id)

        # ── Institute Filters ──
        field_id = self.request.query_params.get('institute_field') or self.request.query_params.get('field')
        if field_id:
            qs = qs.filter(institute_field_id=field_id)

        edu_sys_id = self.request.query_params.get('institute_education_system') or self.request.query_params.get('education_system')
        if edu_sys_id:
            qs = qs.filter(institute_education_system_id=edu_sys_id)

        inst_spec_id = self.request.query_params.get('institute_specialization')
        if inst_spec_id:
            qs = qs.filter(institute_specialization_id=inst_spec_id)

        inst_level_id = self.request.query_params.get('institute_level')
        if inst_level_id:
            qs = qs.filter(institute_level_id=inst_level_id)

        # Active filter
        is_active = self.request.query_params.get('is_active')
        if is_active is not None and is_active != '':
            if is_active in [True, 'true', 'True', 1, '1']:
                qs = qs.filter(is_active=True)
            elif is_active in [False, 'false', 'False', 0, '0']:
                qs = qs.filter(is_active=False)

        # Search Query
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(name_ar__icontains=search) |
                Q(name_en__icontains=search) |
                Q(academic_number__icontains=search) |
                Q(student_id__icontains=search) |
                Q(parent_name__icontains=search) |
                Q(phone_number__icontains=search) |
                Q(organization__name_ar__icontains=search) |
                Q(university_specialization__name_ar__icontains=search) |
                Q(institute_specialization__name_ar__icontains=search)
            )

        return qs.order_by('-academic_number')

    def _check_duplication_before_write(self, request, instance=None):
        """Enforce Control-parity triple identity block + same-org soft duplication warning."""
        from django.core.exceptions import ValidationError as DjangoValidationError
        from rest_framework.exceptions import ValidationError as DRFValidationError

        data = request.data
        name_ar = data.get('name_ar', getattr(instance, 'name_ar', None))
        directorate = data.get('directorate', getattr(instance, 'directorate_id', None))
        birthdate = data.get('birthdate', getattr(instance, 'birthdate', None))
        if birthdate == '':
            birthdate = None

        # Layer 1 (Hard block): identical (name_ar, directorate, birthdate)
        try:
            validate_student_triple_identity(
                Student,
                name_ar,
                directorate,
                birthdate,
                exclude_pk=instance.pk if instance else None,
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)

        # Layer 2 (Soft warning): identical name_ar in the same organization
        ignore_raw = str(data.get('ignore_duplication_warning', 'false')).strip().lower()
        if ignore_raw in ('true', '1', 'yes'):
            return None

        org = data.get('organization', getattr(instance, 'organization_id', None))
        birth_place = data.get('birth_place', getattr(instance, 'birth_place', None))
        reg_date = data.get('registration_date', getattr(instance, 'registration_date_id', None))
        matches = find_duplicate_students_in_organization(
            Student,
            organization=org,
            name_ar=name_ar,
            birth_place=birth_place,
            registration_date=reg_date,
            exclude_pk=instance.pk if instance else None,
        )
        if matches:
            return Response(
                build_duplicate_warning_payload(matches, birth_place=birth_place),
                status=status.HTTP_409_CONFLICT,
            )
        return None

    def create(self, request, *args, **kwargs):
        warning_resp = self._check_duplication_before_write(request, instance=None)
        if warning_resp is not None:
            return warning_resp
        return super().create(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        warning_resp = self._check_duplication_before_write(request, instance=instance)
        if warning_resp is not None:
            return warning_resp
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        warning_resp = self._check_duplication_before_write(request, instance=instance)
        if warning_resp is not None:
            return warning_resp
        return super().partial_update(request, *args, **kwargs)

    @action(detail=True, methods=['get'], url_path='approval-details')
    def approval_details(self, request, pk=None):
        student = self.get_object()
        return Response({'success': True, 'data': serialize_student_approval_detail(student, request=request)})

    @action(detail=True, methods=['post'], url_path='quick-update')
    def quick_update(self, request, pk=None):
        student = self.get_object()
        data = apply_student_quick_update(student, request.data, request.FILES, request=request)
        return Response({'success': True, 'message': 'تم حفظ التعديلات بنجاح', 'data': data})

    @action(detail=True, methods=['post'], url_path='approve')
    def approve(self, request, pk=None):
        student = self.get_object()
        data = approve_student_record(student, request.user, request=request)
        return Response({'success': True, 'message': 'تم اعتماد الطالب بنجاح', 'data': data})
