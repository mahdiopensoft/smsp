from django.db import transaction
from django.db.models import Count, Q
from rest_framework import serializers
from OpenSoftCoreV41.utils.classes.serializers import DynamicFieldsModelSerializer

from bank.models.ApprovalWorkflow import (
    QuestionApprovalAction,
    QuestionApprovalStage,
    QuestionApprovalWorkflow,
)
from bank.models.Question import Question
from bank.services.approval_workflow_service import get_user_display_name


class QuestionApprovalStageSerializer(DynamicFieldsModelSerializer):
    id = serializers.IntegerField(required=False, allow_null=True)
    stage_order = serializers.IntegerField(required=False)
    assigned_user_name = serializers.SerializerMethodField(read_only=True)
    assigned_user_username = serializers.SerializerMethodField(read_only=True)
    backup_user_name = serializers.SerializerMethodField(read_only=True)
    pending_questions_count = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = QuestionApprovalStage
        fields = [
            'id',
            'stage_order',
            'name',
            'assigned_user',
            'assigned_user_name',
            'assigned_user_username',
            'backup_user',
            'backup_user_name',
            'require_checklist',
            'can_edit_question',
            'is_active',
            'pending_questions_count',
        ]

    def get_assigned_user_name(self, obj):
        return get_user_display_name(getattr(obj, 'assigned_user', None))

    def get_assigned_user_username(self, obj):
        u = getattr(obj, 'assigned_user', None)
        return getattr(u, 'username', None) if u else None

    def get_backup_user_name(self, obj):
        return get_user_display_name(getattr(obj, 'backup_user', None))

    def get_pending_questions_count(self, obj):
        if hasattr(obj, 'pending_cnt'):
            return obj.pending_cnt or 0
        if not obj.pk:
            return 0
        return Question.objects.filter(
            current_approval_stage_id=obj.pk,
            status=Question.StatusChoices.PENDING,
            is_deleted=False,
        ).count()


class QuestionApprovalWorkflowSerializer(DynamicFieldsModelSerializer):
    stages = QuestionApprovalStageSerializer(many=True, required=False)
    subject_name = serializers.SerializerMethodField(read_only=True)
    subject_id = serializers.SerializerMethodField(read_only=True)
    institution_type_display = serializers.CharField(
        source='get_institution_type_display', read_only=True
    )
    created_by_name = serializers.SerializerMethodField(read_only=True)
    stages_count = serializers.SerializerMethodField(read_only=True)
    pending_questions_count = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = QuestionApprovalWorkflow
        fields = [
            'id',
            'name',
            'description',
            'institution_type',
            'institution_type_display',
            'school_subject',
            'university_subject',
            'institute_subject',
            'subject_id',
            'subject_name',
            'is_default',
            'is_active',
            'allow_self_review',
            'created_by',
            'created_by_name',
            'stages_count',
            'pending_questions_count',
            'stages',
            'created_at',
        ]
        read_only_fields = ['id', 'created_by', 'created_at']

    def get_subject_obj(self, obj):
        if obj.institution_type == 'school' and obj.school_subject_id:
            return obj.school_subject
        if obj.institution_type == 'university' and obj.university_subject_id:
            return obj.university_subject
        if obj.institution_type == 'institute' and obj.institute_subject_id:
            return obj.institute_subject
        return obj.school_subject or obj.university_subject or obj.institute_subject

    def get_subject_name(self, obj):
        sub = self.get_subject_obj(obj)
        return getattr(sub, 'name_ar', None) or (str(sub) if sub else None)

    def get_subject_id(self, obj):
        sub = self.get_subject_obj(obj)
        return sub.pk if sub else None

    def get_created_by_name(self, obj):
        return get_user_display_name(getattr(obj, 'created_by', None))

    def get_stages_count(self, obj):
        if hasattr(obj, '_active_stages_cache'):
            return len(obj._active_stages_cache)
        return obj.stages.filter(is_active=True, is_deleted=False).count()

    def get_pending_questions_count(self, obj):
        if hasattr(obj, 'pending_cnt'):
            return obj.pending_cnt or 0
        if not obj.pk:
            return 0
        return Question.objects.filter(
            approval_workflow_id=obj.pk,
            status=Question.StatusChoices.PENDING,
            is_deleted=False,
        ).count()

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        active_stages = (
            instance.stages.filter(is_deleted=False)
            .annotate(
                pending_cnt=Count(
                    'current_questions',
                    filter=Q(
                        current_questions__status=Question.StatusChoices.PENDING,
                        current_questions__is_deleted=False,
                    ),
                )
            )
            .select_related('assigned_user', 'backup_user')
            .order_by('stage_order', 'id')
        )
        ret['stages'] = QuestionApprovalStageSerializer(active_stages, many=True).data
        ret['stages_count'] = sum(1 for st in ret['stages'] if st.get('is_active', True))
        return ret

    def validate(self, attrs):
        inst = attrs.get('institution_type', getattr(self.instance, 'institution_type', 'all'))
        # Clear irrelevant subject FKs when scope changes
        if inst == 'all':
            attrs['school_subject'] = None
            attrs['university_subject'] = None
            attrs['institute_subject'] = None
        elif inst == 'school':
            attrs['university_subject'] = None
            attrs['institute_subject'] = None
        elif inst == 'university':
            attrs['school_subject'] = None
            attrs['institute_subject'] = None
        elif inst == 'institute':
            attrs['school_subject'] = None
            attrs['university_subject'] = None

        stages_data = self.initial_data.get('stages')
        is_active = attrs.get('is_active', getattr(self.instance, 'is_active', True))
        if stages_data is not None and is_active:
            active_stages = [s for s in stages_data if s.get('is_active', True)]
            if len(active_stages) < 1:
                raise serializers.ValidationError(
                    {'stages': 'يجب إضافة محكّم واحد نشط على الأقل في مسار الاعتماد النشط.'}
                )
        elif self.instance is None and is_active:
            raise serializers.ValidationError(
                {'stages': 'يجب تحديد مراحل المحكّمين عند إنشاء مسار الاعتماد.'}
            )

        return attrs

    def _sync_default_flag(self, workflow):
        if not workflow.is_default:
            return
        QuestionApprovalWorkflow.objects.filter(
            is_deleted=False,
            institution_type=workflow.institution_type,
            school_subject_id=workflow.school_subject_id,
            university_subject_id=workflow.university_subject_id,
            institute_subject_id=workflow.institute_subject_id,
        ).exclude(pk=workflow.pk).update(is_default=False)

    def _sync_stages(self, workflow, stages_payload, actor=None):
        existing_map = {
            st.id: st
            for st in QuestionApprovalStage.objects.filter(workflow=workflow, is_deleted=False).select_related(
                'assigned_user'
            )
        }
        incoming_ids = {
            int(s['id'])
            for s in stages_payload
            if s.get('id') and int(s['id']) in existing_map
        }

        # 1. Check stages being removed or deactivated for pending in-flight questions
        for st_id, old_st in existing_map.items():
            pending_cnt = Question.objects.filter(
                current_approval_stage=old_st,
                status=Question.StatusChoices.PENDING,
                is_deleted=False,
            ).count()
            if st_id not in incoming_ids:
                if pending_cnt > 0:
                    raise serializers.ValidationError(
                        {
                            'stages': (
                                f"لا يمكن حذف المرحلة «{old_st.name}» لوجود ({pending_cnt}) سؤال قيد المراجعة واقف عليها حالياً. "
                                f"يمكنك تغيير المحكّم المُسند للمرحلة بدلاً من حذفها."
                            )
                        }
                    )
                old_st.is_deleted = True
                old_st.is_active = False
                old_st.save(update_fields=['is_deleted', 'is_active'])

        # 2. Temporarily shift stage_order of surviving rows to avoid unique constraint collision while reordering
        if incoming_ids:
            for idx_offset, st_id in enumerate(sorted(incoming_ids), start=1):
                QuestionApprovalStage.objects.filter(pk=st_id).update(stage_order=10000 + idx_offset)

        # 3. Upsert stages with normalized sequential stage_order (1..N)
        for idx, st_data in enumerate(stages_payload, start=1):
            st_id = int(st_data['id']) if st_data.get('id') and int(st_data['id']) in existing_map else None
            st_name = str(st_data.get('name') or f'المحكّم رقم {idx}').strip()
            assigned_user = st_data.get('assigned_user')
            if isinstance(assigned_user, QuestionApprovalStage):
                assigned_user_id = assigned_user.pk
            elif hasattr(assigned_user, 'pk'):
                assigned_user_id = assigned_user.pk
            else:
                assigned_user_id = int(assigned_user) if assigned_user else None

            if not assigned_user_id:
                raise serializers.ValidationError(
                    {'stages': f'يجب إسناد مستخدم محكّم للمرحلة «{st_name}».'}
                )

            backup_user = st_data.get('backup_user')
            backup_user_id = (
                backup_user.pk
                if hasattr(backup_user, 'pk')
                else (int(backup_user) if backup_user else None)
            )
            if backup_user_id == assigned_user_id:
                backup_user_id = None

            require_checklist = bool(st_data.get('require_checklist', False))
            can_edit_question = bool(st_data.get('can_edit_question', False))
            is_st_active = bool(st_data.get('is_active', True))

            if st_id:
                old_st = existing_map[st_id]
                old_user_id = old_st.assigned_user_id

                if not is_st_active:
                    pending_cnt = Question.objects.filter(
                        current_approval_stage=old_st,
                        status=Question.StatusChoices.PENDING,
                        is_deleted=False,
                    ).count()
                    if pending_cnt > 0:
                        raise serializers.ValidationError(
                            {
                                'stages': (
                                    f"لا يمكن تعطيل المرحلة «{old_st.name}» لوجود ({pending_cnt}) سؤال قيد المراجعة عليها حالياً."
                                )
                            }
                        )

                old_st.stage_order = idx
                old_st.name = st_name
                old_st.assigned_user_id = assigned_user_id
                old_st.backup_user_id = backup_user_id
                old_st.require_checklist = require_checklist
                old_st.can_edit_question = can_edit_question
                old_st.is_active = is_st_active
                old_st.save()

                # Sync any in-flight questions if stage order or assigned reviewer changed
                affected_qs = list(
                    Question.objects.filter(
                        current_approval_stage=old_st,
                        status=Question.StatusChoices.PENDING,
                        is_deleted=False,
                    )
                )
                if affected_qs:
                    Question.objects.filter(pk__in=[q.pk for q in affected_qs]).update(
                        current_stage_order=idx,
                        current_reviewer_id=assigned_user_id,
                    )
                    if old_user_id != assigned_user_id:
                        old_st.refresh_from_db()
                        for q in affected_qs:
                            QuestionApprovalAction.objects.create(
                                question=q,
                                workflow=workflow,
                                action=QuestionApprovalAction.ActionTypeChoices.REASSIGN,
                                from_stage=old_st,
                                from_stage_order=idx,
                                from_stage_name=st_name,
                                to_stage=old_st,
                                to_stage_order=idx,
                                to_stage_name=st_name,
                                actor=actor,
                                target_user_id=assigned_user_id,
                                comment=f"تحديث المحكّم المُسند للمرحلة «{st_name}»",
                            )
            else:
                QuestionApprovalStage.objects.create(
                    workflow=workflow,
                    stage_order=idx,
                    name=st_name,
                    assigned_user_id=assigned_user_id,
                    backup_user_id=backup_user_id,
                    require_checklist=require_checklist,
                    can_edit_question=can_edit_question,
                    is_active=is_st_active,
                )

    def create(self, validated_data):
        validated_data.pop('stages', None)
        raw_stages = self.initial_data.get('stages', [])
        request = self.context.get('request')
        actor = request.user if (request and getattr(request.user, 'is_authenticated', False)) else None

        with transaction.atomic():
            workflow = QuestionApprovalWorkflow.objects.create(created_by=actor, **validated_data)
            self._sync_default_flag(workflow)
            self._sync_stages(workflow, raw_stages, actor=actor)
        return workflow

    def update(self, instance, validated_data):
        validated_data.pop('stages', None)
        raw_stages = self.initial_data.get('stages', None)
        request = self.context.get('request')
        actor = request.user if (request and getattr(request.user, 'is_authenticated', False)) else None

        with transaction.atomic():
            for attr, val in validated_data.items():
                setattr(instance, attr, val)
            instance.save()
            self._sync_default_flag(instance)
            if raw_stages is not None:
                self._sync_stages(instance, raw_stages, actor=actor)
        return instance
