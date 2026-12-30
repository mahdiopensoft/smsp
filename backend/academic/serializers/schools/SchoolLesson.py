from django.db import transaction
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from rest_framework.validators import UniqueValidator
from academic.models.schools.SchoolLesson import SchoolLesson
from academic.utils.ordering import get_next_order, move_to_order, shift_for_insert
from academic.utils.sync_validators import strip_sync_unique_validators
from academic.validators import validate_arabic_text, validate_english_text, validate_strict_int
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


def get_lesson_order_scope(unit_id):
    return {'unit_id': unit_id}


def get_next_lesson_order(unit_id=None):
    if not unit_id:
        return 1
    return get_next_order(SchoolLesson, 'order', scope=get_lesson_order_scope(unit_id))


class SchoolLessonSerializer(DynamicFieldsModelSerializer):
    unit_name = serializers.CharField(source='unit.name_ar', read_only=True)
    class_track_name = serializers.SerializerMethodField(read_only=True)
    subject_name = serializers.SerializerMethodField(read_only=True)
    subject = serializers.SerializerMethodField(read_only=True)
    stage = serializers.SerializerMethodField(read_only=True)
    class_track = serializers.SerializerMethodField(read_only=True)
    semester = serializers.SerializerMethodField(read_only=True)
    semester_name = serializers.SerializerMethodField(read_only=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._order_shift_notice = None
        order_field = self.fields.get('order')
        if order_field is not None:
            order_field.validators = [
                v for v in order_field.validators
                if not isinstance(v, UniqueValidator)
            ]

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        if not ret.get('school_subject') and ret.get('subject'):
            ret['school_subject'] = ret['subject']
        if self._order_shift_notice:
            ret['order_shift_notice'] = self._order_shift_notice
        return ret

    class Meta:
        model = SchoolLesson
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']
        extra_kwargs = {
            'order': {'required': False, 'allow_null': True},
        }

    def get_validators(self):
        return strip_sync_unique_validators(
            super().get_validators(),
            excluded_fields=('unit', 'order', 'name_ar'),
        )

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'subject' in data and not data.get('school_subject'):
            data['school_subject'] = data.get('subject')
        if (not self.instance and 'order' not in data) or ('order' in data and data.get('order') in ('', None)):
            data['order'] = None
        if 'name_en' in data and isinstance(data.get('name_en'), str):
            data['name_en'] = data['name_en'].strip() or None
        return super().to_internal_value(data)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        instance_id = self.instance.id if self.instance else None

        unit = attrs.get('unit') if 'unit' in attrs else getattr(self.instance, 'unit', None)
        unit_id = unit.id if hasattr(unit, 'id') else unit
        if not unit_id:
            raise serializers.ValidationError({'unit': _("الوحدة الدراسية مطلوبة.")})

        unit_subj_id = None
        unit_subj_obj = None
        if hasattr(unit, 'school_subject_id'):
            if unit.school_subject_id:
                unit_subj_id = unit.school_subject_id
                unit_subj_obj = unit.school_subject
            elif getattr(unit, 'class_subject', None) and unit.class_subject.school_subject_id:
                unit_subj_id = unit.class_subject.school_subject_id
                unit_subj_obj = unit.class_subject.school_subject

        if unit_subj_id:
            if 'school_subject' in attrs and attrs.get('school_subject') is not None:
                ss = attrs['school_subject']
                ss_id = ss.id if hasattr(ss, 'id') else ss
                if ss_id != unit_subj_id:
                    raise serializers.ValidationError({'school_subject': _("المادة الدراسية لا تطابق مادة الوحدة المختارة.")})
            elif unit_subj_obj is not None and ('unit' in attrs or not getattr(self.instance, 'school_subject_id', None)):
                attrs['school_subject'] = unit_subj_obj

        raw_name_ar = attrs.get('name_ar') if 'name_ar' in attrs else getattr(self.instance, 'name_ar', None)
        try:
            clean_name = validate_arabic_text(raw_name_ar, label=_("اسم الدرس (عربي)"), required=True)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({'name_ar': exc.detail})
        attrs['name_ar'] = clean_name

        qs_name = SchoolLesson.objects.filter(unit_id=unit_id, name_ar__iexact=clean_name, is_deleted=False)
        if instance_id:
            qs_name = qs_name.exclude(id=instance_id)
        if qs_name.exists():
            raise serializers.ValidationError({'name_ar': _("هذا الدرس مسجل مسبقاً في نفس الوحدة الدراسية.")})

        raw_name_en = attrs.get('name_en') if 'name_en' in attrs else getattr(self.instance, 'name_en', None)
        try:
            clean_name_en = validate_english_text(raw_name_en, label=_("اسم الدرس (إنجليزي)"), required=False)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({'name_en': exc.detail})
        if 'name_en' in attrs:
            attrs['name_en'] = clean_name_en
        if clean_name_en:
            qs_en = SchoolLesson.objects.filter(unit_id=unit_id, name_en__iexact=clean_name_en, is_deleted=False)
            if instance_id:
                qs_en = qs_en.exclude(id=instance_id)
            if qs_en.exists():
                raise serializers.ValidationError({'name_en': _("الاسم الإنجليزي للدرس مسجل مسبقاً في نفس الوحدة الدراسية.")})

        if 'order' in attrs:
            order = attrs.get('order')
        elif self.instance:
            order = self.instance.order
        else:
            order = None

        if order is None:
            if not self.instance:
                attrs['order'] = get_next_lesson_order(unit_id)
            else:
                raise serializers.ValidationError({'order': _("ترتيب الدرس مطلوب عند التعديل.")})
        else:
            try:
                order = validate_strict_int(order, label=_("ترتيب الدرس"), min_value=1, max_value=1000, allow_null=False)
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({'order': exc.detail})
            attrs['order'] = order

        return attrs

    def create(self, validated_data):
        with transaction.atomic():
            unit = validated_data.get('unit')
            unit_id = unit.id if hasattr(unit, 'id') else unit
            scope = get_lesson_order_scope(unit_id)
            target_order = validated_data.get('order')
            if target_order is None:
                target_order = get_next_lesson_order(unit_id)
                validated_data['order'] = target_order
                occupant = None
            else:
                occupant = shift_for_insert(SchoolLesson, 'order', target_order, scope=scope)
            if occupant:
                self._order_shift_notice = (
                    f"الترتيب ({target_order}) كان مخصصاً للدرس «{occupant.name_ar}» ضمن نفس الوحدة؛ "
                    f"تم حفظ الدرس في الترتيب ({target_order}) وإزاحة الدروس التالية في نفس الوحدة تلقائياً."
                )
            return super().create(validated_data)

    def update(self, instance, validated_data):
        with transaction.atomic():
            old_unit_id = instance.unit_id
            new_unit = validated_data.get('unit', instance.unit)
            new_unit_id = new_unit.id if hasattr(new_unit, 'id') else new_unit
            new_order = validated_data.pop('order', None)

            if new_unit_id != old_unit_id:
                new_scope = get_lesson_order_scope(new_unit_id)
                if new_order is None:
                    target_order = get_next_lesson_order(new_unit_id)
                    occupant = None
                else:
                    target_order = new_order
                    occupant = shift_for_insert(SchoolLesson, 'order', target_order, scope=new_scope)
                validated_data['order'] = target_order
                if occupant:
                    self._order_shift_notice = (
                        f"الترتيب ({target_order}) كان مخصصاً للدرس «{occupant.name_ar}» ضمن الوحدة الجديدة؛ "
                        f"تم نقل الدرس إلى الترتيب ({target_order}) وإزاحة الدروس التالية في الوحدة الجديدة تلقائياً."
                    )
            elif new_order is not None and new_order != instance.order:
                scope = get_lesson_order_scope(old_unit_id)
                occupant = move_to_order(SchoolLesson, 'order', instance, new_order, scope=scope)
                if occupant:
                    self._order_shift_notice = (
                        f"الترتيب ({new_order}) كان مخصصاً للدرس «{occupant.name_ar}» ضمن نفس الوحدة؛ "
                        f"تم نقل الدرس إلى الترتيب ({new_order}) وإزاحة الدروس المتأثرة في نفس الوحدة تلقائياً."
                    )
            return super().update(instance, validated_data)

    def get_class_track_name(self, obj):
        if obj.unit and obj.unit.class_subject and getattr(obj.unit.class_subject, 'class_track', None):
            return str(obj.unit.class_subject.class_track)
        return None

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

    def get_semester_name(self, obj):
        if obj.unit and getattr(obj.unit, 'semester', None):
            return obj.unit.semester.name_ar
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
