from rest_framework import serializers, status
from OpenSoftCoreV41.utils.classes.serializers import DynamicFieldsModelSerializer
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from OpenSoftCoreV41.utils.services.deletion_service_for_api import DeletionService
from OpenSoftCoreV41.utils.helpers.exceptions.response_handler import ResponseHandler
from rest_framework.decorators import action
from rest_framework.response import Response

from exams.models.Exam import Exam
from exams.models.PrintSettingsProfile import PrintSettingsProfile
from exams.services.envelope_packing_service import (
    get_or_create_default_print_profile,
    resolve_effective_print_profile,
)


class PrintSettingsProfileSerializer(DynamicFieldsModelSerializer):
    scope_mode_display = serializers.CharField(source='get_scope_mode_display', read_only=True)
    packing_strategy_display = serializers.CharField(source='get_packing_strategy_display', read_only=True)
    center_boundary_mode_display = serializers.CharField(source='get_center_boundary_mode_display', read_only=True)
    envelope_cover_timing_display = serializers.CharField(source='get_envelope_cover_timing_display', read_only=True)
    remainder_policy_display = serializers.CharField(source='get_remainder_policy_display', read_only=True)
    reserve_mode_display = serializers.CharField(source='get_reserve_mode_display', read_only=True)
    sheet_order_display = serializers.CharField(source='get_sheet_order_display', read_only=True)
    question_paper_layout_display = serializers.CharField(source='get_question_paper_layout_display', read_only=True)
    document_bundling_mode_display = serializers.CharField(source='get_document_bundling_mode_display', read_only=True)

    def validate_name(self, value):
        cleaned = str(value or '').strip()
        if not cleaned:
            raise serializers.ValidationError('يرجى إدخال اسم ملف الإعدادات.')
        return cleaned

    class Meta:
        model = PrintSettingsProfile
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'created_by', 'is_deleted']


class PrintSettingsProfileMVS(AllMVS):
    """
    REST API لملفات الإعدادات الديناميكية للطباعة والمظاريف.
    Endpoint: /api/exams/print-settings/
    """
    queryset = PrintSettingsProfile.objects.all()
    serializer_class = PrintSettingsProfileSerializer
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'disactive', 'restore',
    ]

    def get_queryset(self):
        qs = PrintSettingsProfile.objects.filter(is_deleted=False)
        include_overrides = self.request.query_params.get('include_overrides')
        if include_overrides not in ('1', 'true', 'True'):
            qs = qs.filter(exam__isnull=True)
        scope_mode = self.request.query_params.get('scope_mode')
        if scope_mode and scope_mode != 'all':
            qs = qs.filter(scope_mode__in=['all', scope_mode])
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            from django.db.models import Q
            search_q = (
                Q(name__icontains=search)
                | Q(description__icontains=search)
                | Q(header_line_1__icontains=search)
                | Q(header_line_2__icontains=search)
                | Q(header_line_3__icontains=search)
            )
            if search.isdigit():
                num_val = int(search)
                if 0 <= num_val <= 2_147_483_647:
                    search_q |= Q(envelope_capacity=num_val) | Q(export_dpi=num_val)
            qs = qs.filter(search_q)
        return qs.order_by('-is_default', '-id')

    def list(self, request, *args, **kwargs):
        # Ensure system always has at least one official default profile
        get_or_create_default_print_profile(user=request.user if request.user.is_authenticated else None)
        qs = self.get_queryset()
        data = self.get_serializer(qs, many=True).data
        return Response({
            'success': True,
            'count': len(data),
            'results': data,
        })

    def perform_create(self, serializer):
        user = self.request.user if self.request.user.is_authenticated else None
        is_def = serializer.validated_data.get('is_default', False)
        scope_mode = serializer.validated_data.get('scope_mode', PrintSettingsProfile.ScopeMode.ALL)
        exam_obj = serializer.validated_data.get('exam')
        if is_def and exam_obj is None:
            PrintSettingsProfile.objects.filter(
                exam__isnull=True, scope_mode=scope_mode, is_deleted=False
            ).update(is_default=False)
        serializer.save(created_by=user)

    def perform_update(self, serializer):
        is_def = serializer.validated_data.get('is_default', serializer.instance.is_default)
        scope_mode = serializer.validated_data.get('scope_mode', serializer.instance.scope_mode)
        if is_def and serializer.instance.exam_id is None:
            PrintSettingsProfile.objects.filter(
                exam__isnull=True, scope_mode=scope_mode, is_deleted=False
            ).exclude(pk=serializer.instance.pk).update(is_default=False)
        serializer.save()

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.is_default and instance.exam_id is None:
            other = PrintSettingsProfile.objects.filter(
                exam__isnull=True, is_deleted=False
            ).exclude(pk=instance.pk).first()
            if other:
                other.is_default = True
                other.save(update_fields=['is_default'])
            instance.is_default = False
            instance.save(update_fields=['is_default'])
        result = DeletionService.delete_single_object(
            queryset=PrintSettingsProfile.objects.all_objects(),
            obj_id=instance.pk,
            force_delete=True,
        )
        return ResponseHandler._create_response(
            data=result["data"],
            status_code=result["status"],
            success=result["status"] == status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'], url_path='set-default')
    def set_default(self, request, pk=None):
        profile = self.get_object()
        if profile.exam_id is not None:
            return Response(
                {'success': False, 'message': 'لا يمكن تعيين تخصيص اختبار محدد كإعداد افتراضي عام.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        PrintSettingsProfile.objects.filter(
            exam__isnull=True, scope_mode=profile.scope_mode, is_deleted=False
        ).update(is_default=False)
        profile.is_default = True
        profile.save(update_fields=['is_default'])
        return Response({
            'success': True,
            'message': f'تم اعتماد «{profile.name}» كإعداد افتراضي بنجاح.',
            'data': self.get_serializer(profile).data,
        })

    @action(detail=False, methods=['get'], url_path=r'for-exam/(?P<exam_id>\d+)')
    def for_exam(self, request, exam_id=None):
        """Returns the effective PrintSettingsProfile for an exam + all available global profiles."""
        try:
            exam = Exam.objects.get(pk=exam_id, is_deleted=False)
        except Exam.DoesNotExist:
            return Response({'success': False, 'message': 'الاختبار غير موجود'}, status=status.HTTP_404_NOT_FOUND)

        exam_scope = getattr(exam, 'creation_mode', 'bank_generated') or 'bank_generated'
        effective = resolve_effective_print_profile(exam, user=request.user if request.user.is_authenticated else None)
        has_override = effective.exam_id == exam.id
        global_profiles = PrintSettingsProfile.objects.filter(
            exam__isnull=True,
            is_deleted=False,
            scope_mode__in=[PrintSettingsProfile.ScopeMode.ALL, exam_scope],
        ).order_by('-is_default', '-id')
        return Response({
            'success': True,
            'has_override': has_override,
            'effective': self.get_serializer(effective).data,
            'profiles': self.get_serializer(global_profiles, many=True).data,
        })

    @action(detail=False, methods=['post'], url_path=r'save-for-exam/(?P<exam_id>\d+)')
    def save_for_exam(self, request, exam_id=None):
        """Creates or updates an exam-specific PrintSettingsProfile override (or links to a global profile)."""
        try:
            exam = Exam.objects.get(pk=exam_id, is_deleted=False)
        except Exam.DoesNotExist:
            return Response({'success': False, 'message': 'الاختبار غير موجود'}, status=status.HTTP_404_NOT_FOUND)

        from exams.services.printing.print_governance_service import check_print_settings_change_guard
        guard_err = check_print_settings_change_guard(exam)
        if guard_err:
            return Response(guard_err, status=status.HTTP_409_CONFLICT)

        # Option A: Reset back to global profile
        if request.data.get('reset_to_default'):
            PrintSettingsProfile.objects.filter(exam=exam, is_deleted=False).update(is_deleted=True)
            effective = resolve_effective_print_profile(exam)
            return Response({
                'success': True,
                'message': 'تمت إعادة الاختبار لاستخدام الإعداد الافتراضي العام.',
                'has_override': False,
                'effective': self.get_serializer(effective).data,
            })

        payload = dict(request.data)
        payload.pop('id', None)
        payload.pop('created_at', None)
        payload.pop('created_by', None)
        payload['exam'] = exam.id
        payload['is_default'] = False
        payload['scope_mode'] = getattr(exam, 'creation_mode', 'bank_generated') or 'bank_generated'
        if not payload.get('name'):
            payload['name'] = f"تخصيص طباعة — {exam.title}"

        existing = PrintSettingsProfile.objects.filter(exam=exam, is_deleted=False).first()
        if existing:
            serializer = self.get_serializer(existing, data=payload, partial=True)
        else:
            serializer = self.get_serializer(data=payload)
        serializer.is_valid(raise_exception=True)
        saved = serializer.save(created_by=request.user if request.user.is_authenticated else None)

        return Response({
            'success': True,
            'message': 'تم حفظ إعدادات الطباعة والمظاريف المخصصة لهذا الاختبار بنجاح.',
            'has_override': True,
            'effective': self.get_serializer(saved).data,
        })
