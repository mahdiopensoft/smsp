from django.db import transaction
from rest_framework import serializers
from rest_framework.validators import UniqueValidator
from academic.models.schools.SchoolUnit import SchoolUnit
from academic.utils.ordering import get_next_order, move_to_order, shift_for_insert
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


def _resolve_class_subject(class_track_id, school_subject):
    if not class_track_id or not school_subject:
        return None
    from academic.models.schools.SchoolClassSubject import SchoolClassSubject
    subj_id = school_subject.id if hasattr(school_subject, 'id') else school_subject
    cs = SchoolClassSubject.objects.filter(
        class_track_id=class_track_id,
        school_subject_id=subj_id,
    ).first()
    if not cs:
        cs = SchoolClassSubject.objects.filter(
            class_track_id=class_track_id,
            subject_id=subj_id,
        ).first()
    return cs


def get_next_unit_order(class_subject_id=None, school_subject_id=None, semester_id=None):
    return get_next_order(SchoolUnit, 'order')


class SchoolUnitSerializer(DynamicFieldsModelSerializer):
    semester_name = serializers.CharField(source='semester.name_ar', read_only=True)
    class_subject_name = serializers.SerializerMethodField(read_only=True)
    class_track_name = serializers.SerializerMethodField(read_only=True)
    subject_name = serializers.SerializerMethodField(read_only=True)
    class_track = serializers.IntegerField(required=False, allow_null=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        order_field = self.fields.get('order')
        if order_field is not None:
            order_field.validators = [
                v for v in order_field.validators
                if not isinstance(v, UniqueValidator)
            ]

    class Meta:
        model = SchoolUnit
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']
        extra_kwargs = {
            'order': {'required': False, 'allow_null': True},
        }

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'order' in data and data.get('order') in ('', None):
            data['order'] = None
        return super().to_internal_value(data)

    def get_class_subject_name(self, obj):
        if obj.class_subject_id and obj.class_subject:
            return str(obj.class_subject)
        return None

    def get_class_track_name(self, obj):
        if obj.class_subject and getattr(obj.class_subject, 'class_track', None):
            return str(obj.class_subject.class_track)
        return None

    def get_subject_name(self, obj):
        if obj.school_subject:
            return obj.school_subject.name_ar
        if obj.class_subject:
            if getattr(obj.class_subject, 'school_subject', None):
                return obj.class_subject.school_subject.name_ar
            if getattr(obj.class_subject, 'subject', None):
                return obj.class_subject.subject.name_ar
        return None

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        if instance.class_subject and instance.class_subject.class_track_id:
            ret['class_track'] = instance.class_subject.class_track_id
        if not ret.get('school_subject') and instance.class_subject:
            ret['school_subject'] = (
                instance.class_subject.school_subject_id
                or instance.class_subject.subject_id
            )
        return ret

    def validate(self, attrs):
        class_track_id = attrs.get('class_track')
        if class_track_id is None and self.instance and self.instance.class_subject:
            class_track_id = self.instance.class_subject.class_track_id

        school_subject = attrs.get('school_subject')
        if school_subject is None and self.instance:
            school_subject = self.instance.school_subject

        semester = attrs.get('semester')
        if 'semester' not in attrs and self.instance:
            semester = self.instance.semester
        semester_id = semester.id if hasattr(semester, 'id') else semester

        class_subject = attrs.get('class_subject')
        if class_track_id and school_subject:
            resolved_cs = _resolve_class_subject(class_track_id, school_subject)
            if not resolved_cs:
                raise serializers.ValidationError({
                    'school_subject': 'المادة الدراسية المحددة غير مرتبطة بمسار الصف المختار.'
                })
            class_subject = resolved_cs
            attrs['class_subject'] = resolved_cs
        elif not class_subject and self.instance:
            class_subject = self.instance.class_subject

        name_ar = attrs.get('name_ar')
        if name_ar is None and self.instance:
            name_ar = self.instance.name_ar
        name_ar = (name_ar or '').strip()

        if 'order' in attrs:
            order = attrs.get('order')
        elif self.instance:
            order = self.instance.order
        else:
            order = None

        if order is None:
            if not self.instance:
                attrs['order'] = get_next_unit_order()
            else:
                raise serializers.ValidationError({'order': 'ترتيب الوحدة مطلوب عند التعديل.'})
        elif order < 1 or order > 1000:
            raise serializers.ValidationError({'order': 'ترتيب الوحدة يجب أن يكون بين 1 و 1000.'})

        instance_id = self.instance.id if self.instance else None

        if class_subject:
            if name_ar:
                qs_name = SchoolUnit.objects.filter(
                    class_subject=class_subject,
                    semester_id=semester_id,
                    name_ar=name_ar,
                    is_deleted=False,
                )
                if instance_id:
                    qs_name = qs_name.exclude(id=instance_id)
                if qs_name.exists():
                    raise serializers.ValidationError({
                        'name_ar': 'الوحدة الدراسية بهذا الاسم موجودة مسبقاً لهذا الصف والمسار والمادة والفصل الدراسي.'
                    })

            name_en = attrs.get('name_en')
            if name_en is None and self.instance:
                name_en = self.instance.name_en
            name_en = (name_en or '').strip()
            if name_en:
                qs_en = SchoolUnit.objects.filter(
                    class_subject=class_subject,
                    semester_id=semester_id,
                    name_en=name_en,
                    is_deleted=False,
                )
                if instance_id:
                    qs_en = qs_en.exclude(id=instance_id)
                if qs_en.exists():
                    raise serializers.ValidationError({
                        'name_en': 'اسم الوحدة باللغة الإنجليزية موجود مسبقاً لهذا الصف والمسار والمادة والفصل الدراسي.'
                    })

        return super().validate(attrs)

    def create(self, validated_data):
        with transaction.atomic():
            class_track_id = validated_data.pop('class_track', None)
            school_subject = validated_data.get('school_subject')
            if class_track_id and school_subject and not validated_data.get('class_subject'):
                cs = _resolve_class_subject(class_track_id, school_subject)
                if cs:
                    validated_data['class_subject'] = cs
            target_order = validated_data.get('order')
            if target_order is None:
                target_order = get_next_order(SchoolUnit, 'order')
                validated_data['order'] = target_order
            else:
                shift_for_insert(SchoolUnit, 'order', target_order)
            return super().create(validated_data)

    def update(self, instance, validated_data):
        with transaction.atomic():
            class_track_id = validated_data.pop('class_track', None)
            school_subject = validated_data.get('school_subject', instance.school_subject)
            if class_track_id and school_subject:
                cs = _resolve_class_subject(class_track_id, school_subject)
                if cs:
                    validated_data['class_subject'] = cs
            new_order = validated_data.pop('order', None)
            if new_order is not None and new_order != instance.order:
                move_to_order(SchoolUnit, 'order', instance, new_order)
            return super().update(instance, validated_data)
