from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from academic.models.universities.UniversitySemester import UniversitySemester
from config.imports.viewmodel_core import DynamicFieldsModelSerializer

class UniversitySemesterSerializer(DynamicFieldsModelSerializer):
    class Meta:
        model = UniversitySemester
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def validate(self, attrs):
        attrs = super().validate(attrs)
        instance_id = self.instance.id if self.instance else None

        name_ar = attrs.get('name_ar') if 'name_ar' in attrs else getattr(self.instance, 'name_ar', None)
        if not name_ar or not str(name_ar).strip():
            raise serializers.ValidationError({'name_ar': _("اسم الفصل الدراسي (عربي) مطلوب.")})
        clean_name = str(name_ar).strip()
        if 'name_ar' in attrs:
            attrs['name_ar'] = clean_name

        qs_name = UniversitySemester.objects.filter(name_ar__iexact=clean_name, is_deleted=False)
        if instance_id:
            qs_name = qs_name.exclude(id=instance_id)
        if qs_name.exists():
            raise serializers.ValidationError({'name_ar': _("اسم الفصل الدراسي مسجل مسبقاً، يرجى إدخال اسم فريد.")})

        order = attrs.get('order') if 'order' in attrs else getattr(self.instance, 'order', None)
        if order is not None:
            qs_order = UniversitySemester.objects.filter(order=order, is_deleted=False)
            if instance_id:
                qs_order = qs_order.exclude(id=instance_id)
            if qs_order.exists():
                raise serializers.ValidationError({'order': _("ترتيب الفصل الدراسي مسجل مسبقاً لفصل آخر.")})

        return attrs

SemesterSerializer = UniversitySemesterSerializer
