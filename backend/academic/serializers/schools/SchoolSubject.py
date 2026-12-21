from rest_framework import serializers
from django.db.models import Max
from django.utils.translation import gettext_lazy as _
from academic.models.schools.SchoolSubject import SchoolSubject
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


def get_next_subject_order():
    """Return the next free subject_order (1..1000) among active (non-deleted) school subjects."""
    qs = SchoolSubject._base_manager.filter(is_deleted=False)
    max_order = qs.aggregate(m=Max('subject_order'))['m'] or 0
    if max_order < 1000:
        return max_order + 1
    used = set(qs.values_list('subject_order', flat=True))
    for candidate in range(1, 1001):
        if candidate not in used:
            return candidate
    raise serializers.ValidationError({
        "subject_order": _("تم الوصول إلى الحد الأقصى لترتيب المواد (1000).")
    })


class SchoolSubjectSerializer(DynamicFieldsModelSerializer):
    code = serializers.CharField(source='subject_code', read_only=True)
    active = serializers.BooleanField(source='is_active', read_only=True)

    def to_internal_value(self, data):
        if hasattr(data, 'copy'):
            data = data.copy()
        elif isinstance(data, dict):
            data = dict(data)
        if isinstance(data, dict):
            if 'code' in data and ('subject_code' not in data or data.get('subject_code') in (None, '')):
                data['subject_code'] = data['code']
            if 'active' in data and 'is_active' not in data:
                data['is_active'] = data['active']
            if 'subject_order' in data and data.get('subject_order') in ('', None):
                data['subject_order'] = None
            for opt_field in ('subject_code', 'name_en', 'note'):
                if opt_field in data and isinstance(data[opt_field], str):
                    cleaned = data[opt_field].strip()
                    data[opt_field] = cleaned if cleaned else None
        return super().to_internal_value(data)

    class Meta:
        model = SchoolSubject
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']
        extra_kwargs = {
            'subject_order': {'required': False, 'allow_null': True},
        }

    def get_validators(self):
        return strip_sync_unique_validators(
            super().get_validators(),
            ('control_id', 'subject_code', 'name_ar', 'name_en', 'subject_order'),
        )

    def validate(self, attrs):
        instance_id = self.instance.id if self.instance else None

        # 1. التحقق من إلزامية وتفرد اسم المادة بالعربية (name_ar)
        if 'name_ar' in attrs:
            name_ar = attrs.get('name_ar')
            if not name_ar or not str(name_ar).strip():
                raise serializers.ValidationError({
                    "name_ar": _("اسم المادة باللغة العربية مطلوب.")
                })
        elif not self.instance or not (self.instance.name_ar and str(self.instance.name_ar).strip()):
            raise serializers.ValidationError({
                "name_ar": _("اسم المادة باللغة العربية مطلوب.")
            })
        else:
            name_ar = self.instance.name_ar

        name_ar_clean = str(name_ar).strip()
        attrs['name_ar'] = name_ar_clean
        qs_ar = SchoolSubject.objects.filter(
            name_ar__iexact=name_ar_clean,
            is_deleted=False
        )
        if instance_id:
            qs_ar = qs_ar.exclude(id=instance_id)
        if qs_ar.exists():
            raise serializers.ValidationError({
                "name_ar": _("اسم المادة باللغة العربية مسجل مسبقاً، يرجى إدخال اسم فريد.")
            })

        # 2. التحقق من تفرد اسم المادة بالإنجليزية (name_en)
        name_en = attrs.get('name_en') if 'name_en' in attrs else (self.instance.name_en if self.instance else None)
        if name_en is not None and str(name_en).strip():
            name_en_clean = str(name_en).strip()
            qs_en = SchoolSubject.objects.filter(
                name_en__iexact=name_en_clean,
                is_deleted=False
            )
            if instance_id:
                qs_en = qs_en.exclude(id=instance_id)
            if qs_en.exists():
                raise serializers.ValidationError({
                    "name_en": _("اسم المادة باللغة الإنجليزية مسجل مسبقاً، يرجى إدخال اسم فريد.")
                })

        # 3. التحقق من تفرد كود المادة (subject_code)
        subject_code = attrs.get('subject_code') if 'subject_code' in attrs else (self.instance.subject_code if self.instance else None)
        if subject_code is not None and str(subject_code).strip():
            code_clean = str(subject_code).strip()
            attrs['subject_code'] = code_clean
            qs_code = SchoolSubject.objects.filter(
                subject_code__iexact=code_clean,
                is_deleted=False
            )
            if instance_id:
                qs_code = qs_code.exclude(id=instance_id)
            if qs_code.exists():
                raise serializers.ValidationError({
                    "subject_code": _("كود المادة مسجل مسبقاً، يرجى اختيار كود فريد.")
                })

        # 4. التوليد التلقائي والتحقق من حدود وتفرد ترتيب المادة (subject_order)
        if 'subject_order' in attrs:
            subject_order = attrs.get('subject_order')
        elif self.instance:
            subject_order = self.instance.subject_order
        else:
            subject_order = None

        if subject_order is None:
            if not self.instance:
                attrs['subject_order'] = get_next_subject_order()
            else:
                raise serializers.ValidationError({
                    "subject_order": _("ترتيب المادة مطلوب عند التعديل.")
                })
        else:
            if subject_order < 1 or subject_order > 1000:
                raise serializers.ValidationError({
                    "subject_order": _("ترتيب المادة يجب أن يكون بين 1 و 1000.")
                })
            qs_order = SchoolSubject.objects.filter(
                subject_order=subject_order,
                is_deleted=False
            )
            if instance_id:
                qs_order = qs_order.exclude(id=instance_id)
            if qs_order.exists():
                raise serializers.ValidationError({
                    "subject_order": _("ترتيب المادة مسجل مسبقاً، يرجى اختيار ترتيب آخر.")
                })

        validate_drf_unique_sync_field(SchoolSubject, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لمادة أخرى."))
        return attrs

