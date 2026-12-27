from OpenSoftCoreV41.utils.helpers.exceptions import ValidationException
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from OpenSoftCoreV41.utils.model_view_set.query_set import QuerySetForOrderingAndSearchMVS
from OpenSoftCoreV41.utils.services.ordering import ModelQuerySetForOrderingAndSearchMVS
from exams.models.CurriculumExclusion import CurriculumExclusion
from exams.serializers.CurriculumExclusion import CurriculumExclusionSerializer
from academic.choices.school_choices import normalize_stage_value
from academic.models.common.AcademicYear import AcademicYear
from academic.models.universities.UniversityUnit import UniversityUnit
from academic.models.universities.UniversityLesson import UniversityLesson
from academic.models.schools.SchoolUnit import SchoolUnit
from academic.models.schools.SchoolLesson import SchoolLesson
from academic.models.institutes.InstituteUnit import InstituteUnit
from academic.models.institutes.InstituteLesson import InstituteLesson
from bank.models.AuditLog import AuditLog
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction
from django.db.models import Q

class CurriculumExclusionMVS(AllMVS):
    """
    Dedicated ModelViewSet for Curriculum Exclusions (المحذوفات من المنهج والمقررات).
    Endpoint: /api/exams/curriculum-exclusions/
    Allows defining omitted units and lessons per academic year for schools, universities, and institutes.
    """
    queryset = CurriculumExclusion.objects.select_related(
        'academic_year',
        'class_track',
        'subject',
        'school_subject',
        'class_subject',
        'class_subject__school_subject',
        'college',
        'department',
        'specialization',
        'semester_subject',
        'institute_field',
        'institute_education_system',
        'institute_specialization',
        'institute_curriculum',
        'institute_subject',
        'unit',
        'lesson',
        'school_unit',
        'school_lesson',
        'school_lesson__unit',
        'institute_unit',
        'institute_lesson',
        'institute_lesson__unit',
        'createdBy'
    ).filter(is_deleted=False).order_by('-created_at')

    serializer_class = CurriculumExclusionSerializer
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'disactive', 'restore'
    ]

    filterset_fields = {
        'academic_year': ['exact'],
        'institution_type': ['exact'],
        'stage': ['exact'],
        'class_track': ['exact'],
        'subject': ['exact'],
        'school_subject': ['exact'],
        'class_subject': ['exact'],
        'college': ['exact'],
        'department': ['exact'],
        'specialization': ['exact'],
        'semester_subject': ['exact'],
        'institute_field': ['exact'],
        'institute_education_system': ['exact'],
        'institute_specialization': ['exact'],
        'institute_curriculum': ['exact'],
        'institute_subject': ['exact'],
        'exclusion_type': ['exact'],
        'unit': ['exact'],
        'lesson': ['exact'],
        'is_active': ['exact'],
    }

    def get_queryset(self):
        params = self.request.query_params
        search = (params.get('search') or '').strip()
        if search:
            qs = super(QuerySetForOrderingAndSearchMVS, self).get_queryset()
            order_by = params.get('sort_by')
            if order_by:
                try:
                    qs = ModelQuerySetForOrderingAndSearchMVS.apply_ordering_multifields(qs, order_by)
                except ValidationException:
                    raise
                except Exception:
                    raise ValidationException(message='معامل الترتيب غير صالح.')
        else:
            qs = super().get_queryset()

        academic_year_id = params.get('academic_year') or params.get('academic_year_id')
        if academic_year_id:
            qs = qs.filter(academic_year_id=academic_year_id)

        inst_type = params.get('institution_type')
        if inst_type and inst_type != 'all':
            qs = qs.filter(institution_type=inst_type)

        exclusion_type = params.get('exclusion_type')
        if exclusion_type and exclusion_type != 'all':
            qs = qs.filter(exclusion_type=exclusion_type)

        subject_id = params.get('subject_id') or params.get('subject')
        if subject_id:
            qs = qs.filter(
                Q(school_subject_id=subject_id) |
                Q(subject_id=subject_id) |
                Q(class_subject__school_subject_id=subject_id) |
                Q(semester_subject__fk_subject_id=subject_id) |
                Q(institute_subject_id=subject_id)
            )

        stage_val = normalize_stage_value(params.get('stage_id') or params.get('stage'))
        if stage_val is not None:
            qs = qs.filter(stage=stage_val)

        class_track_id = params.get('class_track_id') or params.get('class_track')
        if class_track_id:
            qs = qs.filter(class_track_id=class_track_id)

        college_id = params.get('college_id') or params.get('college')
        if college_id:
            qs = qs.filter(college_id=college_id)

        department_id = params.get('department_id') or params.get('department')
        if department_id:
            qs = qs.filter(department_id=department_id)

        specialization_id = params.get('specialization_id') or params.get('specialization')
        if specialization_id:
            qs = qs.filter(specialization_id=specialization_id)

        semester_subject_id = params.get('semester_subject_id') or params.get('semester_subject')
        if semester_subject_id:
            qs = qs.filter(semester_subject_id=semester_subject_id)

        if search:
            qs = qs.filter(
                Q(reason__icontains=search) |
                Q(unit__name_ar__icontains=search) |
                Q(lesson__name_ar__icontains=search) |
                Q(school_unit__name_ar__icontains=search) |
                Q(school_lesson__name_ar__icontains=search) |
                Q(institute_unit__name_ar__icontains=search) |
                Q(institute_lesson__name_ar__icontains=search) |
                Q(subject__name_ar__icontains=search) |
                Q(school_subject__name_ar__icontains=search) |
                Q(institute_subject__name_ar__icontains=search) |
                Q(class_subject__school_subject__name_ar__icontains=search)
            )

        return qs

    @action(detail=False, methods=['get'], url_path='tree-for-subject')
    def tree_for_subject(self, request):
        """
        Returns full hierarchy of Units and child Lessons for a specified subject,
        annotated with whether each unit or lesson is excluded for the given academic year.
        """
        year_id = request.query_params.get('year_id') or request.query_params.get('academic_year')
        inst_type = request.query_params.get('institution_type') or 'school'

        # 1. Resolve Academic Year
        if not year_id:
            current_year = AcademicYear.objects.filter(is_current=True, is_deleted=False).first()
            if not current_year:
                current_year = AcademicYear.objects.filter(is_active=True, is_deleted=False).first()
            if not current_year:
                current_year = AcademicYear.objects.first()
            year_id = current_year.id if current_year else None

        if not year_id:
            return Response({"success": False, "message": "يرجى تحديد العام الدراسي"}, status=status.HTTP_400_BAD_REQUEST)

        # 2. Query Units & Lessons based on institution type
        units = []
        lessons_by_unit = {}

        subject_id = request.query_params.get('subject_id') or request.query_params.get('subject')
        stage_id = request.query_params.get('stage_id') or request.query_params.get('stage')
        class_track_id = request.query_params.get('class_track_id') or request.query_params.get('class_track')
        semester_subject_id = request.query_params.get('semester_subject_id') or request.query_params.get('semester_subject')
        institute_subject_id = request.query_params.get('institute_subject_id') or request.query_params.get('institute_subject')

        if inst_type == 'school':
            school_units_qs = SchoolUnit.objects.filter(is_deleted=False)
            if class_track_id:
                school_units_qs = school_units_qs.filter(
                    Q(class_subject__class_track_id=class_track_id) |
                    Q(class_subject__isnull=True, school_subject__class_subjects__class_track_id=class_track_id)
                )
            if subject_id:
                school_units_qs = school_units_qs.filter(
                    Q(school_subject_id=subject_id) |
                    Q(class_subject__school_subject_id=subject_id)
                )

            units = list(school_units_qs.distinct().order_by('order', 'id'))
            unit_ids = [u.id for u in units]

            if unit_ids:
                lessons_qs = SchoolLesson.objects.filter(unit_id__in=unit_ids, is_deleted=False).order_by('order', 'id')
                for les in lessons_qs:
                    lessons_by_unit.setdefault(les.unit_id, []).append(les)

        elif inst_type == 'university':
            univ_units_qs = UniversityUnit.objects.filter(is_deleted=False)
            if semester_subject_id:
                univ_units_qs = univ_units_qs.filter(semester_subject_id=semester_subject_id)
            elif subject_id:
                univ_units_qs = univ_units_qs.filter(semester_subject__fk_subject_id=subject_id)

            units = list(univ_units_qs.distinct().order_by('order', 'id'))
            unit_ids = [u.id for u in units]

            if unit_ids:
                lessons_qs = UniversityLesson.objects.filter(unit_id__in=unit_ids, is_deleted=False).order_by('order', 'id')
                for les in lessons_qs:
                    lessons_by_unit.setdefault(les.unit_id, []).append(les)

        elif inst_type == 'institute':
            inst_units_qs = InstituteUnit.objects.filter(is_deleted=False)
            if institute_subject_id:
                inst_units_qs = inst_units_qs.filter(subject_id=institute_subject_id)
            units = list(inst_units_qs.distinct().order_by('order', 'id'))
            unit_ids = [u.id for u in units]
            if unit_ids:
                lessons_qs = InstituteLesson.objects.filter(unit_id__in=unit_ids, is_deleted=False).order_by('order', 'id')
                for les in lessons_qs:
                    lessons_by_unit.setdefault(les.unit_id, []).append(les)

        # 3. Query Existing Exclusions for this Year & Institution Type
        exclusions_qs = CurriculumExclusion.objects.filter(
            academic_year_id=year_id,
            institution_type=inst_type,
            is_active=True,
            is_deleted=False
        )

        all_lesson_ids = [les.id for u_lessons in lessons_by_unit.values() for les in u_lessons]
        if inst_type == 'school':
            relevant_exclusions = exclusions_qs.filter(
                Q(school_unit_id__in=unit_ids) | Q(school_lesson_id__in=all_lesson_ids)
            )
            unit_fk_attr, lesson_fk_attr = 'school_unit_id', 'school_lesson_id'
        elif inst_type == 'institute':
            relevant_exclusions = exclusions_qs.filter(
                Q(institute_unit_id__in=unit_ids) | Q(institute_lesson_id__in=all_lesson_ids)
            )
            unit_fk_attr, lesson_fk_attr = 'institute_unit_id', 'institute_lesson_id'
        else:
            relevant_exclusions = exclusions_qs.filter(
                Q(unit_id__in=unit_ids) | Q(lesson_id__in=all_lesson_ids)
            )
            unit_fk_attr, lesson_fk_attr = 'unit_id', 'lesson_id'

        excluded_units_map = {}
        excluded_lessons_map = {}
        for ex in relevant_exclusions:
            u_fk = getattr(ex, unit_fk_attr, None)
            l_fk = getattr(ex, lesson_fk_attr, None)
            if ex.exclusion_type == 'unit' and u_fk:
                excluded_units_map[u_fk] = {
                    'exclusion_id': ex.id,
                    'reason': ex.reason or '',
                }
            elif ex.exclusion_type == 'lesson' and l_fk:
                excluded_lessons_map[l_fk] = {
                    'exclusion_id': ex.id,
                    'reason': ex.reason or '',
                }

        # 4. Build Tree Response
        tree = []
        total_lessons_count = 0
        excluded_lessons_count = 0
        excluded_units_count = 0

        for u in units:
            u_ex = excluded_units_map.get(u.id)
            is_unit_excluded = bool(u_ex)
            if is_unit_excluded:
                excluded_units_count += 1

            u_lessons = lessons_by_unit.get(u.id, [])
            serialized_lessons = []
            for l in u_lessons:
                total_lessons_count += 1
                l_ex = excluded_lessons_map.get(l.id)
                # If parent unit is excluded, lesson is effectively excluded as well
                is_lesson_excluded = is_unit_excluded or bool(l_ex)
                if is_lesson_excluded:
                    excluded_lessons_count += 1

                serialized_lessons.append({
                    'id': l.id,
                    'name': getattr(l, 'name_ar', '') or getattr(l, 'name_en', '') or f"درس #{l.id}",
                    'order': getattr(l, 'order', 1),
                    'is_excluded': is_lesson_excluded,
                    'is_directly_excluded': bool(l_ex),
                    'exclusion_id': l_ex['exclusion_id'] if l_ex else (u_ex['exclusion_id'] if u_ex else None),
                    'reason': (l_ex['reason'] if l_ex else '') or (u_ex['reason'] if u_ex else ''),
                })

            tree.append({
                'id': u.id,
                'name': getattr(u, 'name_ar', '') or getattr(u, 'name_en', '') or f"وحدة #{u.id}",
                'order': getattr(u, 'order', 1),
                'is_excluded': is_unit_excluded,
                'exclusion_id': u_ex['exclusion_id'] if u_ex else None,
                'reason': u_ex['reason'] if u_ex else '',
                'lessons_count': len(u_lessons),
                'lessons': serialized_lessons
            })

        return Response({
            'success': True,
            'academic_year_id': year_id,
            'has_existing_exclusions': bool(excluded_units_map or excluded_lessons_map),
            'units_count': len(units),
            'excluded_units_count': excluded_units_count,
            'total_lessons_count': total_lessons_count,
            'excluded_lessons_count': excluded_lessons_count,
            'tree': tree
        })

    def _extract_id_list(self, request, kwargs):
        raw = request.data
        if isinstance(raw, list):
            return raw
        if isinstance(raw, dict) and isinstance(raw.get('ids'), list):
            return raw['ids']
        if kwargs.get('pk') and str(kwargs['pk']).isdigit():
            return [int(kwargs['pk'])]
        return [raw] if str(raw).isdigit() else []

    def destroy(self, request, *args, **kwargs):
        """Delete a grouped exclusion row by expanding to all sibling records (preserving `is_active` for clean core restore)."""
        from OpenSoftCoreV41.utils.helpers.exceptions import PermissionDeniedException, ErrorMessages
        from OpenSoftCoreV41.utils.helpers.exceptions.response_handler import ResponseHandler
        from OpenSoftCoreV41.utils.services.deletion_service_for_api import DeletionService
        from exams.services.curriculum_exclusion_service import expand_exclusion_group_ids

        if 'destroy' not in getattr(self, 'enable_actions', []):
            raise PermissionDeniedException(message=str(ErrorMessages.OPERATION_NOT_ALLOWED))

        expanded_ids = expand_exclusion_group_ids(self._extract_id_list(request, kwargs))
        if not expanded_ids:
            return super().destroy(request, *args, **kwargs)

        with transaction.atomic():
            mgr = self.__class__.queryset.model.objects
            qs = mgr.all_objects() if hasattr(mgr, 'all_objects') else mgr.all()
            result = DeletionService.delete_bulk_objects(queryset=qs, ids_to_delete=expanded_ids, force_delete=False)
        return ResponseHandler._create_response(data=result["data"], status_code=result["status"])

    @action(detail=False, methods=['get'], url_path='grouped')
    def grouped(self, request):
        """Return curriculum exclusions grouped into one summary row per subject & academic year."""
        from exams.services.curriculum_exclusion_service import build_grouped_exclusions_response

        qs = self.get_queryset()
        page = request.query_params.get('page', 1)
        page_size = request.query_params.get('page_size') or request.query_params.get('perPage') or 10
        return Response(build_grouped_exclusions_response(qs, page=page, page_size=page_size))

    @action(detail=False, methods=['post'], url_path='toggle-group-active')
    def toggle_group_active(self, request):
        """Toggle `is_active` for all exclusion rows of a grouped subject entry."""
        from exams.services.curriculum_exclusion_service import toggle_grouped_exclusions_active

        raw_active = request.data.get('is_active')
        next_active = raw_active if isinstance(raw_active, bool) else str(raw_active).strip().lower() in ('1', 'true', 'yes')
        try:
            res = toggle_grouped_exclusions_active(request.data.get('exclusion_ids') or [], next_active)
            return Response(res)
        except ValueError as exc:
            return Response({"success": False, "message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'], url_path='toggle-active')
    def toggle_active(self, request, pk=None):
        """Toggle or set `is_active` on an exclusion record while keeping it visible in the table."""
        obj = CurriculumExclusion.objects.filter(pk=pk, is_deleted=False).first()
        if not obj:
            return Response({"success": False, "message": "السجل غير موجود"}, status=status.HTTP_404_NOT_FOUND)

        if 'is_active' in request.data:
            raw = request.data.get('is_active')
            next_active = raw if isinstance(raw, bool) else str(raw).strip().lower() in ('1', 'true', 'yes')
        else:
            next_active = not bool(obj.is_active)

        obj.is_active = next_active
        obj.save(update_fields=['is_active'])
        return Response({
            "success": True,
            "id": obj.id,
            "is_active": obj.is_active,
            "message": "تم إعادة تفعيل الاستبعاد بنجاح" if obj.is_active else "تم إلغاء الحذف وتضمين المحتوى في المنهج بنجاح",
        })

    @action(detail=False, methods=['post'], url_path='batch-sync')
    def batch_sync(self, request):
        """Atomically synchronizes curriculum exclusions for a given subject & year."""
        from exams.services.curriculum_exclusion_service import (
            DuplicateExclusionError,
            sync_curriculum_exclusions_batch,
        )

        try:
            result = sync_curriculum_exclusions_batch(request.data, request.user)
            return Response(result)
        except DuplicateExclusionError as exc:
            return Response(
                {"success": False, "code": "DUPLICATE_NO_CHANGES", "message": str(exc)},
                status=status.HTTP_409_CONFLICT,
            )
        except ValueError as exc:
            return Response({"success": False, "message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as exc:
            return Response(
                {"success": False, "message": f"حدث خطأ أثناء حفظ المحذوفات: {exc}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=['get'], url_path='active-ids')
    def active_ids(self, request):
        """
        Fast API to get all excluded unit and lesson IDs for a specific year and subject.
        Used by ExamCreateView and TOS to filter blueprint or exclude from candidate questions.
        """
        year_id = request.query_params.get('year_id') or request.query_params.get('academic_year')
        inst_type = request.query_params.get('institution_type')

        if not year_id:
            current_year = AcademicYear.objects.filter(is_current=True, is_deleted=False).first()
            if current_year:
                year_id = current_year.id

        qs = CurriculumExclusion.objects.filter(is_active=True, is_deleted=False)
        if year_id:
            qs = qs.filter(academic_year_id=year_id)
        if inst_type and inst_type != 'all':
            qs = qs.filter(institution_type=inst_type)

        subject_id = request.query_params.get('subject_id')
        if subject_id:
            qs = qs.filter(
                Q(school_subject_id=subject_id) |
                Q(subject_id=subject_id) |
                Q(class_subject__school_subject_id=subject_id) |
                Q(semester_subject__fk_subject_id=subject_id) |
                Q(institute_subject_id=subject_id)
            )

        if inst_type == 'school':
            excluded_unit_ids = list(qs.filter(exclusion_type='unit', school_unit__isnull=False).values_list('school_unit_id', flat=True).distinct())
            excluded_lesson_ids = list(qs.filter(exclusion_type='lesson', school_lesson__isnull=False).values_list('school_lesson_id', flat=True).distinct())
            if excluded_unit_ids:
                unit_lesson_ids = list(SchoolLesson.objects.filter(unit_id__in=excluded_unit_ids).values_list('id', flat=True).distinct())
                excluded_lesson_ids = list(set(excluded_lesson_ids + unit_lesson_ids))
        elif inst_type == 'institute':
            excluded_unit_ids = list(qs.filter(exclusion_type='unit', institute_unit__isnull=False).values_list('institute_unit_id', flat=True).distinct())
            excluded_lesson_ids = list(qs.filter(exclusion_type='lesson', institute_lesson__isnull=False).values_list('institute_lesson_id', flat=True).distinct())
            if excluded_unit_ids:
                unit_lesson_ids = list(InstituteLesson.objects.filter(unit_id__in=excluded_unit_ids).values_list('id', flat=True).distinct())
                excluded_lesson_ids = list(set(excluded_lesson_ids + unit_lesson_ids))
        else:
            excluded_unit_ids = list(qs.filter(exclusion_type='unit', unit__isnull=False).values_list('unit_id', flat=True).distinct())
            excluded_lesson_ids = list(qs.filter(exclusion_type='lesson', lesson__isnull=False).values_list('lesson_id', flat=True).distinct())
            if excluded_unit_ids:
                unit_lesson_ids = list(UniversityLesson.objects.filter(unit_id__in=excluded_unit_ids).values_list('id', flat=True).distinct())
                excluded_lesson_ids = list(set(excluded_lesson_ids + unit_lesson_ids))

        return Response({
            "success": True,
            "academic_year_id": year_id,
            "excluded_unit_ids": excluded_unit_ids,
            "excluded_lesson_ids": excluded_lesson_ids
        })
