from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from academic.models.schools.SchoolLesson import SchoolLesson
from config.imports.viewmodel_core import DynamicFieldsModelSerializer

class SchoolLessonSerializer(DynamicFieldsModelSerializer):
    unit_name = serializers.CharField(source='unit.name_ar', read_only=True)
    subject_name = serializers.SerializerMethodField(read_only=True)
    subject = serializers.SerializerMethodField(read_only=True)
    stage = serializers.SerializerMethodField(read_only=True)
    class_track = serializers.SerializerMethodField(read_only=True)
    semester = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = SchoolLesson
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'subject' in data and not data.get('school_subject'):
            data['school_subject'] = data.get('subject')
        return super().to_internal_value(data)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        instance_id = self.instance.id if self.instance else None

        unit = attrs.get('unit') if 'unit' in attrs else getattr(self.instance, 'unit', None)
        unit_id = unit.id if hasattr(unit, 'id') else unit
        if not unit_id:
            raise serializers.ValidationError({'unit': _("الوحدة الدراسية مطلوبة.")})

        name_ar = attrs.get('name_ar') if 'name_ar' in attrs else getattr(self.instance, 'name_ar', None)
        if not name_ar or not str(name_ar).strip():
            raise serializers.ValidationError({'name_ar': _("اسم الدرس (عربي) مطلوب.")})
        clean_name = str(name_ar).strip()
        if 'name_ar' in attrs:
            attrs['name_ar'] = clean_name

        qs_name = SchoolLesson.objects.filter(unit_id=unit_id, name_ar__iexact=clean_name, is_deleted=False)
        if instance_id:
            qs_name = qs_name.exclude(id=instance_id)
        if qs_name.exists():
            raise serializers.ValidationError({'name_ar': _("هذا الدرس مسجل مسبقاً في نفس الوحدة الدراسية.")})

        order = attrs.get('order') if 'order' in attrs else getattr(self.instance, 'order', None)
        if order is not None:
            qs_order = SchoolLesson.objects.filter(unit_id=unit_id, order=order, is_deleted=False)
            if instance_id:
                qs_order = qs_order.exclude(id=instance_id)
            if qs_order.exists():
                raise serializers.ValidationError({'order': _(f"ترتيب الدرس ({order}) مستخدم مسبقاً في نفس الوحدة الدراسية.")})

        return attrs

    def get_subject_name(self, obj):
        if obj.school_subject:
            return obj.school_subject.name_ar
        if obj.unit:
            if obj.unit.school_subject:
                return obj.unit.school_subject.name_ar
            if obj.unit.class_subject and getattr(obj.unit.class_subject, 'school_subject', None):
                return obj.unit.class_subject.school_subject.name_ar
        return None

    def get_subject(self, obj):
        if obj.school_subject_id:
            return obj.school_subject_id
        if obj.unit:
            if obj.unit.school_subject_id:
                return obj.unit.school_subject_id
            if obj.unit.class_subject and getattr(obj.unit.class_subject, 'school_subject_id', None):
                return obj.unit.class_subject.school_subject_id
        return None

    def get_semester(self, obj):
        if obj.unit and obj.unit.semester_id:
            return obj.unit.semester_id
        return None

    def get_class_track(self, obj):
        if obj.unit and obj.unit.class_subject and getattr(obj.unit.class_subject, 'class_track_id', None):
            return obj.unit.class_subject.class_track_id
        return None

    def get_stage(self, obj):
        if (
            obj.unit and 
            obj.unit.class_subject and 
            getattr(obj.unit.class_subject, 'class_track', None) and 
            getattr(obj.unit.class_subject.class_track, 'level', None) and 
            getattr(obj.unit.class_subject.class_track.level, 'stage', None)
        ):
            return obj.unit.class_subject.class_track.level.stage
        return None
