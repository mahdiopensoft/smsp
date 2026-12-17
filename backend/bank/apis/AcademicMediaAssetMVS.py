import hashlib
import mimetypes
from django.db import transaction
from django.db.models import Count, Q
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from bank.models.AcademicMediaAsset import AcademicMediaAsset
from bank.models.AuditLog import AuditLog
from bank.models.Question import Question
from exams.models.ExamQuestionOrder import ExamQuestionOrder


def _compute_sha256(uploaded_file) -> str:
    hasher = hashlib.sha256()
    for chunk in uploaded_file.chunks():
        hasher.update(chunk)
    uploaded_file.seek(0)
    return hasher.hexdigest()


def _auto_fill_hierarchy(attrs: dict) -> dict:
    """
    If the client supplied only lesson (or only unit), automatically infer parent unit/subject
    so the asset appears cleanly under lesson, unit, AND subject scopes!
    """
    inst = attrs.get('institution_type') or 'school'
    if inst == 'school':
        lesson = attrs.get('school_lesson')
        unit = attrs.get('school_unit')
        if lesson and not unit:
            unit = getattr(lesson, 'unit', None)
            if unit:
                attrs['school_unit'] = unit
        if not attrs.get('school_subject'):
            if lesson and getattr(lesson, 'school_subject', None):
                attrs['school_subject'] = lesson.school_subject
            elif unit and getattr(unit, 'school_subject', None):
                attrs['school_subject'] = unit.school_subject
            elif unit and getattr(unit, 'class_subject', None) and getattr(unit.class_subject, 'school_subject', None):
                attrs['school_subject'] = unit.class_subject.school_subject
    elif inst == 'university':
        lesson = attrs.get('university_lesson')
        unit = attrs.get('university_unit')
        if lesson and not unit:
            unit = getattr(lesson, 'unit', None)
            if unit:
                attrs['university_unit'] = unit
        if unit and not attrs.get('university_semester_subject'):
            sem_sub = getattr(unit, 'semester_subject', None)
            if sem_sub:
                attrs['university_semester_subject'] = sem_sub
                if not attrs.get('university_subject') and getattr(sem_sub, 'fk_subject', None):
                    attrs['university_subject'] = sem_sub.fk_subject
    elif inst == 'institute':
        lesson = attrs.get('institute_lesson')
        unit = attrs.get('institute_unit')
        if lesson and not unit:
            unit = getattr(lesson, 'unit', None)
            if unit:
                attrs['institute_unit'] = unit
        if unit and not attrs.get('institute_subject'):
            sub = getattr(unit, 'subject', None)
            if sub:
                attrs['institute_subject'] = sub
    return attrs


class AcademicMediaAssetSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField(read_only=True)
    usage_count = serializers.SerializerMethodField(read_only=True)
    used_in_approved_exam = serializers.SerializerMethodField(read_only=True)
    scope_label = serializers.SerializerMethodField(read_only=True)
    asset_type_display = serializers.CharField(source='get_asset_type_display', read_only=True)
    uploaded_by_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = AcademicMediaAsset
        fields = [
            'id',
            'title',
            'description',
            'tags',
            'asset_type',
            'asset_type_display',
            'institution_type',
            'school_subject',
            'school_unit',
            'school_lesson',
            'university_subject',
            'university_semester_subject',
            'university_unit',
            'university_lesson',
            'institute_subject',
            'institute_unit',
            'institute_lesson',
            'file',
            'file_url',
            'content_hash',
            'file_size',
            'mime_type',
            'source_metadata',
            'version',
            'previous_version',
            'is_archived_version',
            'uploaded_by',
            'uploaded_by_name',
            'usage_count',
            'used_in_approved_exam',
            'scope_label',
            'created_at',
        ]
        read_only_fields = ['id', 'content_hash', 'file_size', 'mime_type', 'version', 'previous_version', 'is_archived_version', 'uploaded_by', 'created_at']

    def get_file_url(self, obj):
        if not obj.file:
            return None
        request = self.context.get('request')
        try:
            return request.build_absolute_uri(obj.file.url) if request else obj.file.url
        except Exception:
            return obj.file.url

    def get_usage_count(self, obj):
        if hasattr(obj, '_usage_count'):
            return obj._usage_count
        return obj.questions.filter(is_deleted=False).count()

    def get_used_in_approved_exam(self, obj):
        q_ids = list(obj.questions.filter(is_deleted=False).values_list('id', flat=True))
        if not q_ids:
            return False
        if Question.objects.filter(id__in=q_ids, status=Question.StatusChoices.APPROVED).exists():
            return True
        return ExamQuestionOrder.objects.filter(
            question_id__in=q_ids,
            examVersion__exam__is_approved=True,
            examVersion__exam__is_deleted=False,
        ).exists()

    def get_scope_label(self, obj):
        if obj.institution_type == 'school':
            if obj.school_lesson:
                return f"درس: {obj.school_lesson.name_ar}"
            if obj.school_unit:
                return f"وحدة: {obj.school_unit.name_ar}"
            if obj.school_subject:
                return f"مادة: {obj.school_subject.name_ar}"
        elif obj.institution_type == 'university':
            if obj.university_lesson:
                return f"درس: {obj.university_lesson.name_ar}"
            if obj.university_unit:
                return f"وحدة: {obj.university_unit.name_ar}"
            if obj.university_subject:
                return f"مادة: {obj.university_subject.name_ar}"
        elif obj.institution_type == 'institute':
            if obj.institute_lesson:
                return f"درس: {obj.institute_lesson.name_ar}"
            if obj.institute_unit:
                return f"وحدة: {obj.institute_unit.name_ar}"
            if obj.institute_subject:
                return f"مادة: {obj.institute_subject.name_ar}"
        return 'أرشيف عام'

    def get_uploaded_by_name(self, obj):
        if not obj.uploaded_by:
            return None
        full = f"{obj.uploaded_by.first_name or ''} {obj.uploaded_by.last_name or ''}".strip()
        return full or obj.uploaded_by.username


class AcademicMediaAssetMVS(viewsets.ModelViewSet):
    """
    Academic Image Archive API (REQ-17).
    Endpoint: /api/bank/media-assets/
    Supports hierarchical academic filtering (lesson / unit / subject / all),
    SHA-256 deduplication, safe versioned replace, and safe soft-delete.
    """

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    serializer_class = AcademicMediaAssetSerializer

    def get_queryset(self):
        qs = (
            AcademicMediaAsset.objects.filter(is_deleted=False, is_archived_version=False)
            .select_related(
                'school_subject', 'school_unit', 'school_lesson',
                'university_subject', 'university_semester_subject', 'university_unit', 'university_lesson',
                'institute_subject', 'institute_unit', 'institute_lesson',
                'uploaded_by',
            )
            .annotate(_usage_count=Count('questions', filter=Q(questions__is_deleted=False), distinct=True))
            .order_by('-created_at')
        )

        params = self.request.query_params
        inst_type = params.get('institution_type')
        subject_id = params.get('subject_id')
        semester_subject_id = params.get('semester_subject_id')
        unit_id = params.get('unit_id')
        lesson_id = params.get('lesson_id')
        scope = (params.get('scope') or 'lesson').strip().lower()
        asset_type = params.get('asset_type')
        search = (params.get('search') or '').strip()

        if inst_type and inst_type != 'all':
            qs = qs.filter(institution_type=inst_type)

        if asset_type and asset_type != 'all':
            qs = qs.filter(asset_type=asset_type)

        if search:
            qs = qs.filter(
                Q(title__icontains=search)
                | Q(description__icontains=search)
                | Q(tags__icontains=search)
            )

        # Smart academic scope filter
        if scope == 'lesson' and lesson_id:
            if inst_type == 'university':
                qs = qs.filter(university_lesson_id=lesson_id)
            elif inst_type == 'institute':
                qs = qs.filter(institute_lesson_id=lesson_id)
            else:
                qs = qs.filter(school_lesson_id=lesson_id)
        elif scope == 'unit' and unit_id:
            if inst_type == 'university':
                qs = qs.filter(Q(university_unit_id=unit_id) | Q(university_lesson__unit_id=unit_id))
            elif inst_type == 'institute':
                qs = qs.filter(Q(institute_unit_id=unit_id) | Q(institute_lesson__unit_id=unit_id))
            else:
                qs = qs.filter(Q(school_unit_id=unit_id) | Q(school_lesson__unit_id=unit_id))
        elif scope == 'subject' and (subject_id or semester_subject_id):
            if inst_type == 'university':
                if semester_subject_id:
                    qs = qs.filter(
                        Q(university_semester_subject_id=semester_subject_id)
                        | Q(university_unit__semester_subject_id=semester_subject_id)
                    )
                elif subject_id:
                    qs = qs.filter(university_subject_id=subject_id)
            elif inst_type == 'institute':
                qs = qs.filter(Q(institute_subject_id=subject_id) | Q(institute_unit__subject_id=subject_id))
            else:
                qs = qs.filter(
                    Q(school_subject_id=subject_id)
                    | Q(school_unit__school_subject_id=subject_id)
                    | Q(school_lesson__school_subject_id=subject_id)
                    | Q(school_unit__class_subject__school_subject_id=subject_id)
                    | Q(school_lesson__unit__class_subject__school_subject_id=subject_id)
                )

        return qs

    def create(self, request, *args, **kwargs):
        uploaded = request.FILES.get('file')
        if not uploaded:
            return Response(
                {'success': False, 'message': 'يرجى اختيار ملف صورة للرفع.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        file_hash = _compute_sha256(uploaded)
        mime_type = uploaded.content_type or mimetypes.guess_type(uploaded.name)[0] or 'image/png'

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        attrs = _auto_fill_hierarchy(dict(serializer.validated_data))

        # Deduplicate inside the same subject/sector if exact file already exists
        dup_qs = AcademicMediaAsset.objects.filter(
            is_deleted=False,
            is_archived_version=False,
            content_hash=file_hash,
            institution_type=attrs.get('institution_type', 'school'),
        )
        if attrs.get('school_subject'):
            dup_qs = dup_qs.filter(school_subject=attrs['school_subject'])
        elif attrs.get('university_subject'):
            dup_qs = dup_qs.filter(university_subject=attrs['university_subject'])
        elif attrs.get('institute_subject'):
            dup_qs = dup_qs.filter(institute_subject=attrs['institute_subject'])

        allow_dup = str(request.data.get('allow_duplicate', '')).lower() in ('1', 'true', 'yes')
        existing = dup_qs.first() if not allow_dup else None
        if existing:
            return Response(
                {
                    'success': True,
                    'deduplicated': True,
                    'message': 'هذه الصورة موجودة مسبقاً في أرشيف نفس المادة — تم إرجاع النسخة الموجودة لمنع التكرار.',
                    'data': self.get_serializer(existing).data,
                },
                status=status.HTTP_200_OK,
            )

        with transaction.atomic():
            asset = AcademicMediaAsset.objects.create(
                **attrs,
                content_hash=file_hash,
                file_size=getattr(uploaded, 'size', 0) or 0,
                mime_type=mime_type,
                uploaded_by=request.user if request.user.is_authenticated else None,
            )
            AuditLog.objects.create(
                user=request.user if request.user.is_authenticated else None,
                action=AuditLog.ActionChoices.CREATE,
                resource_type='AcademicMediaAsset',
                resource_id=str(asset.id),
                description=f"إضافة صورة جديدة لأرشيف الوسائط: {asset.title}",
            )

        return Response(
            {
                'success': True,
                'deduplicated': False,
                'message': 'تمت إضافة الصورة إلى أرشيف الوسائط الأكاديمي بنجاح.',
                'data': self.get_serializer(asset).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=['post'], url_path='replace')
    def replace_file(self, request, pk=None):
        """
        Safe Image Replace (REQ-17):
        - If referenced by ANY approved question or approved exam: archives the old version intact
          and creates version + 1 so historical exams NEVER mutate!
        - Otherwise replaces in place and bumps version.
        """
        asset = self.get_object()
        new_file = request.FILES.get('file')
        if not new_file:
            return Response(
                {'success': False, 'message': 'يرجى إرفاق ملف الصورة البديلة.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        new_hash = _compute_sha256(new_file)
        new_mime = new_file.content_type or mimetypes.guess_type(new_file.name)[0] or 'image/png'
        update_drafts = str(request.data.get('update_drafts', 'true')).lower() not in ('0', 'false', 'no')
        new_title = (request.data.get('title') or asset.title).strip() or asset.title

        q_ids = list(asset.questions.filter(is_deleted=False).values_list('id', flat=True))
        in_approved = False
        if q_ids:
            in_approved = (
                Question.objects.filter(id__in=q_ids, status=Question.StatusChoices.APPROVED).exists()
                or ExamQuestionOrder.objects.filter(
                    question_id__in=q_ids,
                    examVersion__exam__is_approved=True,
                    examVersion__exam__is_deleted=False,
                ).exists()
            )

        with transaction.atomic():
            if in_approved:
                # Preserve old asset strictly for approved historical exams/questions
                asset.is_archived_version = True
                asset.save(update_fields=['is_archived_version'])

                new_asset = AcademicMediaAsset.objects.create(
                    title=new_title,
                    description=request.data.get('description', asset.description),
                    tags=request.data.get('tags', asset.tags),
                    asset_type=request.data.get('asset_type', asset.asset_type),
                    institution_type=asset.institution_type,
                    school_subject=asset.school_subject,
                    school_unit=asset.school_unit,
                    school_lesson=asset.school_lesson,
                    university_subject=asset.university_subject,
                    university_semester_subject=asset.university_semester_subject,
                    university_unit=asset.university_unit,
                    university_lesson=asset.university_lesson,
                    institute_subject=asset.institute_subject,
                    institute_unit=asset.institute_unit,
                    institute_lesson=asset.institute_lesson,
                    file=new_file,
                    content_hash=new_hash,
                    file_size=getattr(new_file, 'size', 0) or 0,
                    mime_type=new_mime,
                    source_metadata=asset.source_metadata,
                    version=asset.version + 1,
                    previous_version=asset,
                    uploaded_by=request.user if request.user.is_authenticated else None,
                )
                if update_drafts:
                    Question.objects.filter(
                        media_asset=asset,
                        is_deleted=False,
                    ).exclude(status=Question.StatusChoices.APPROVED).update(media_asset=new_asset)

                AuditLog.objects.create(
                    user=request.user if request.user.is_authenticated else None,
                    action=AuditLog.ActionChoices.UPDATE,
                    resource_type='AcademicMediaAsset',
                    resource_id=str(new_asset.id),
                    description=f"استبدال آمن للصورة #{asset.id} بإنشاء إصدار جديد v{new_asset.version} لحماية الاختبارات المعتمدة",
                )
                return Response({
                    'success': True,
                    'versioned': True,
                    'message': f'تم إنشاء الإصدار الجديد (v{new_asset.version}) مع حفظ النسخة السابقة محمية للاختبارات المعتمدة.',
                    'data': self.get_serializer(new_asset).data,
                })

            # Safe in-place replacement (not used in any approved question/exam)
            asset.title = new_title
            asset.file = new_file
            asset.content_hash = new_hash
            asset.file_size = getattr(new_file, 'size', 0) or 0
            asset.mime_type = new_mime
            asset.version = asset.version + 1
            asset.save()

            AuditLog.objects.create(
                user=request.user if request.user.is_authenticated else None,
                action=AuditLog.ActionChoices.UPDATE,
                resource_type='AcademicMediaAsset',
                resource_id=str(asset.id),
                description=f"استبدال ملف الصورة #{asset.id} (v{asset.version})",
            )
            return Response({
                'success': True,
                'versioned': False,
                'message': f'تم استبدال الصورة بنجاح (الإصدار v{asset.version}).',
                'data': self.get_serializer(asset).data,
            })

    def destroy(self, request, *args, **kwargs):
        """
        Safe Delete (REQ-17):
        - If used in any question, performs Soft Delete so existing questions never break.
        - If unused, deletes cleanly.
        """
        asset = self.get_object()
        usage = asset.questions.filter(is_deleted=False).count()
        with transaction.atomic():
            if usage > 0:
                asset.is_deleted = True
                asset.save(update_fields=['is_deleted'])
                AuditLog.objects.create(
                    user=request.user if request.user.is_authenticated else None,
                    action=AuditLog.ActionChoices.DELETE,
                    resource_type='AcademicMediaAsset',
                    resource_id=str(asset.id),
                    description=f"أرشفة ناعمة (Soft Delete) للصورة #{asset.id} لارتباطها بـ {usage} سؤال",
                )
                return Response({
                    'success': True,
                    'soft_deleted': True,
                    'message': f'تمت إزالة الصورة من الأرشيف بأمان (أرشفة ناعمة) مع الحفاظ عليها في {usage} سؤال مرتبط بها.',
                })
            asset_id = asset.id
            asset.delete()
            AuditLog.objects.create(
                user=request.user if request.user.is_authenticated else None,
                action=AuditLog.ActionChoices.DELETE,
                resource_type='AcademicMediaAsset',
                resource_id=str(asset_id),
                description=f"حذف نهائي للصورة غير المستخدمة #{asset_id}",
            )
            return Response({
                'success': True,
                'soft_deleted': False,
                'message': 'تم حذف الصورة من الأرشيف بنجاح.',
            })
