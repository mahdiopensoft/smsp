from django.db.models import Q
from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.models.schools.SchoolClassSubject import SchoolClassSubject
from academic.models.schools.SchoolSubject import SchoolSubject
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from academic.validators import validate_note_length, validate_strict_int
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class SchoolClassSubjectSerializer(DynamicFieldsModelSerializer):
    class_track_name = serializers.CharField(source='class_track.full_name', read_only=True)
    subject_name = serializers.SerializerMethodField()
    school_subject_name = serializers.CharField(source='school_subject.name_ar', read_only=True)
    subject_code = serializers.CharField(source='school_subject.subject_code', read_only=True)
    fk_class_track = serializers.IntegerField(source='class_track_id', read_only=True)
    fk_class_track__fk_class__name_ar = serializers.CharField(source='class_track.full_name', read_only=True)
    fk_class_track__fk_track__name = serializers.CharField(source='class_track.track.name_ar', read_only=True)
    fk_subject = serializers.SerializerMethodField()
    fk_subject__name_ar = serializers.SerializerMethodField()
    fk_subject__full_name = serializers.CharField(source='full_name', read_only=True)
    active = serializers.BooleanField(source='is_active', read_only=True)
    fk_marks_system = serializers.SerializerMethodField()
    marks_system_name = serializers.CharField(source='marks_system.name', read_only=True)
    grading_system_name = serializers.SerializerMethodField()
    is_double_entry_required = serializers.BooleanField(read_only=True)
    sync_key = serializers.CharField(read_only=True)
    name_ar = serializers.SerializerMethodField()

    def get_fk_marks_system(self, obj):
        return obj.marks_system_id or obj.marks_system_control_id

    def get_grading_system_name(self, obj):
        if getattr(obj, 'marks_system', None):
            return obj.marks_system.name
        if getattr(obj, 'grading_system', None):
            return obj.grading_system.name_ar
        return ''

    def get_subject_name(self, obj):
        if getattr(obj, 'school_subject', None):
            return obj.school_subject.name_ar
        if getattr(obj, 'subject', None):
            return obj.subject.name_ar
        return ''

    def get_fk_subject(self, obj):
        return obj.school_subject_id or obj.subject_id

    def get_fk_subject__name_ar(self, obj):
        return self.get_subject_name(obj) or None

    def get_name_ar(self, obj):
        track_str = obj.class_track.full_name if obj.class_track else ''
        subj_str = self.get_subject_name(obj)
        return f"{track_str} - {subj_str}" if track_str and subj_str else (subj_str or track_str)

    def to_internal_value(self, data):
        if hasattr(data, 'copy'):
            data = data.copy()
        elif isinstance(data, dict):
            data = dict(data)
        if isinstance(data, dict):
            if 'fk_class_track' in data and ('class_track' not in data or data.get('class_track') in (None, '')):
                data['class_track'] = data['fk_class_track']
            if 'fk_subject' in data and ('school_subject' not in data or data.get('school_subject') in (None, '')):
                fk_subj_val = data['fk_subject']
                if isinstance(fk_subj_val, str) and not fk_subj_val.strip().isdigit():
                    cleaned_val = fk_subj_val.strip()
                    ss = (
                        SchoolSubject.objects.filter(is_deleted=False)
                        .filter(Q(subject_code__iexact=cleaned_val) | Q(name_ar__iexact=cleaned_val))
                        .first()
                    )
                    if ss is not None:
                        data['school_subject'] = ss.id
                else:
                    data['school_subject'] = fk_subj_val
            if 'school_subject_id' in data and ('school_subject' not in data or data.get('school_subject') in (None, '')):
                data['school_subject'] = data['school_subject_id']
            if 'active' in data and 'is_active' not in data:
                data['is_active'] = data['active']
            if 'fk_marks_system' in data and ('marks_system' not in data or data.get('marks_system') in (None, '')):
                data['marks_system'] = data['fk_marks_system']
            for nullable_field in ('min_score', 'max_score', 'requires_double_entry', 'marks_system', 'marks_system_control_id'):
                if nullable_field in data and data[nullable_field] == '':
                    data[nullable_field] = None
            if 'note' in data and isinstance(data['note'], str):
                cleaned = data['note'].strip()
                data['note'] = cleaned if cleaned else None
        return super().to_internal_value(data)

    class Meta:
        model = SchoolClassSubject
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(
            super().get_validators(),
            ('control_id', 'class_track', 'school_subject', 'subject'),
        )

    def validate(self, attrs):
        class_track = attrs.get('class_track', getattr(self.instance, 'class_track', None))
        school_subject = attrs.get('school_subject', getattr(self.instance, 'school_subject', None))
        legacy_subject = attrs.get('subject', getattr(self.instance, 'subject', None))
        instance_id = self.instance.id if self.instance else None

        ct_id = class_track.id if hasattr(class_track, 'id') else class_track
        ss_id = school_subject.id if hasattr(school_subject, 'id') else school_subject
        subj_id = legacy_subject.id if hasattr(legacy_subject, 'id') else legacy_subject

        if not ss_id and not subj_id:
            raise serializers.ValidationError({
                "school_subject": _("يجب تحديد المادة الدراسية لمسار الصف.")
            })

        if ct_id and ss_id:
            qs = SchoolClassSubject.objects.filter(
                class_track_id=ct_id,
                school_subject_id=ss_id,
                is_deleted=False,
            )
            if instance_id:
                qs = qs.exclude(id=instance_id)
            if qs.exists():
                raise serializers.ValidationError({
                    "school_subject": _("هذه المادة مضافة مسبقاً لمسار هذا الصف.")
                })

        if ct_id and subj_id:
            qs_legacy = SchoolClassSubject.objects.filter(
                class_track_id=ct_id,
                subject_id=subj_id,
                is_deleted=False,
            )
            if instance_id:
                qs_legacy = qs_legacy.exclude(id=instance_id)
            if qs_legacy.exists():
                raise serializers.ValidationError({
                    "subject": _("هذه المادة مضافة مسبقاً لمسار هذا الصف.")
                })

        raw_min = attrs.get('min_score') if 'min_score' in attrs else getattr(self.instance, 'min_score', None)
        raw_max = attrs.get('max_score') if 'max_score' in attrs else getattr(self.instance, 'max_score', None)
        try:
            min_score = validate_strict_int(raw_min, label=_("درجة الرسوب"), min_value=0, max_value=500, allow_null=True)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"min_score": exc.detail})
        try:
            max_score = validate_strict_int(raw_max, label=_("الدرجة الكبرى"), min_value=1, max_value=500, allow_null=True)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"max_score": exc.detail})
        if 'min_score' in attrs:
            attrs['min_score'] = min_score
        if 'max_score' in attrs:
            attrs['max_score'] = max_score
        if min_score is not None and max_score is not None and min_score >= max_score:
            raise serializers.ValidationError({
                "min_score": _("الدرجة الصغرى يجب أن تكون أقل من الدرجة الكبرى.")
            })

        raw_weight = attrs.get('priority_weight') if 'priority_weight' in attrs else getattr(self.instance, 'priority_weight', 1)
        if raw_weight is not None:
            try:
                priority_weight = validate_strict_int(
                    raw_weight, label=_("وزن الأولوية للرأفة"), min_value=1, max_value=100, allow_null=False
                )
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({"priority_weight": exc.detail})
            if 'priority_weight' in attrs:
                attrs['priority_weight'] = priority_weight

        if 'note' in attrs:
            try:
                attrs['note'] = validate_note_length(attrs.get('note'), label=_("الملاحظة"), max_length=250)
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({"note": exc.detail})

        if 'control_id' in attrs and attrs['control_id'] is not None:
            try:
                attrs['control_id'] = validate_strict_int(attrs['control_id'], label=_("معرف الكنترول"), min_value=1)
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({"control_id": exc.detail})

        validate_drf_unique_sync_field(SchoolClassSubject, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لمادة مسار صف أخرى."))
        return attrs

ClassSubjectSerializer = SchoolClassSubjectSerializer
