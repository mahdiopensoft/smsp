from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.models.schools.SchoolClassTrack import SchoolClassTrack
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from academic.validators import validate_note_length, validate_strict_int
from config.imports.viewmodel_core import DynamicFieldsModelSerializer

class SchoolClassTrackSerializer(DynamicFieldsModelSerializer):
    level_name = serializers.CharField(source='level.name_ar', read_only=True)
    level_code = serializers.CharField(source='level.code', read_only=True)
    level_ministerial = serializers.BooleanField(source='level.ministerial', read_only=True)
    level_stage = serializers.IntegerField(source='level.stage', read_only=True)
    level_stage_name = serializers.CharField(source='level.get_stage_display', read_only=True)
    track_name = serializers.CharField(source='track.name_ar', read_only=True)
    track_code = serializers.CharField(source='track.code', read_only=True)
    fk_class = serializers.IntegerField(source='level_id', read_only=True)
    fk_track = serializers.IntegerField(source='track_id', read_only=True)
    fk_class__name_ar = serializers.CharField(source='full_name', read_only=True)
    fk_track__name_ar = serializers.CharField(source='track.name_ar', read_only=True)
    sync_key = serializers.CharField(read_only=True)
    full_name = serializers.CharField(read_only=True)
    name_ar = serializers.CharField(source='full_name', read_only=True)

    def to_internal_value(self, data):
        if hasattr(data, 'copy'):
            data = data.copy()
        elif isinstance(data, dict):
            data = dict(data)
        if isinstance(data, dict):
            if 'fk_class' in data and ('level' not in data or data.get('level') in (None, '')):
                data['level'] = data['fk_class']
            if 'fk_track' in data and ('track' not in data or data.get('track') in (None, '')):
                data['track'] = data['fk_track']
            if 'note' in data and isinstance(data['note'], str):
                cleaned = data['note'].strip()
                data['note'] = cleaned if cleaned else None
        return super().to_internal_value(data)

    class Meta:
        model = SchoolClassTrack
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), ('control_id', 'level', 'track'))

    def validate(self, attrs):
        level = attrs.get('level', getattr(self.instance, 'level', None))
        track = attrs.get('track', getattr(self.instance, 'track', None))
        instance_id = self.instance.id if self.instance else None
        level_id = level.id if hasattr(level, 'id') else level
        track_id = track.id if hasattr(track, 'id') else track

        if level_id and track_id:
            if (not self.instance or level_id != self.instance.level_id) and level is not None and not getattr(level, 'is_active', True):
                raise serializers.ValidationError({
                    "level": _("لا يمكن ربط صف دراسي غير مفعل بمسار صف.")
                })
            if (not self.instance or track_id != self.instance.track_id) and track is not None and not getattr(track, 'is_active', True):
                raise serializers.ValidationError({
                    "track": _("لا يمكن ربط مسار تعليمي غير نشط بمسار صف.")
                })
            qs = SchoolClassTrack.objects.filter(
                level_id=level_id,
                track_id=track_id,
                is_deleted=False
            )
            if instance_id:
                qs = qs.exclude(id=instance_id)

            if qs.exists():
                raise serializers.ValidationError({
                    "track": _("مسار الصف هذا مسجل مسبقاً (تم ربط هذا الصف الدراسي بهذا المسار التعليمي بالفعل، يرجى اختيار مسار آخر أو صف آخر).")
                })

        is_default = attrs.get('is_default', getattr(self.instance, 'is_default', False))
        is_active = attrs.get('is_active', getattr(self.instance, 'is_active', True))
        if is_default and not is_active:
            raise serializers.ValidationError({
                "is_default": _("لا يمكن تعيين مسار صف غير نشط كمسار افتراضي.")
            })
        if is_default and level_id:
            default_qs = SchoolClassTrack.objects.filter(
                level_id=level_id,
                is_default=True,
                is_deleted=False,
            )
            if instance_id:
                default_qs = default_qs.exclude(id=instance_id)
            if default_qs.exists():
                raise serializers.ValidationError({
                    "is_default": _("يوجد مسار افتراضي آخر لهذا الصف.")
                })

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

        validate_drf_unique_sync_field(SchoolClassTrack, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لمسار صف آخر."))
        return attrs

ClassTrackSerializer = SchoolClassTrackSerializer

