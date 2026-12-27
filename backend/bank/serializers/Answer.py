from rest_framework import serializers
from OpenSoftCoreV41.utils.classes.serializers import DynamicFieldsModelSerializer
from bank.models.Answer import Answer
from bank.serializers.Base64ImageField import Base64ImageField

class AnswerSerializer(DynamicFieldsModelSerializer):
    image = Base64ImageField(required=False, allow_null=True)

    class Meta:
        model = Answer
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        asset = getattr(instance, 'media_asset', None)
        if asset and asset.file:
            request = self.context.get('request') if isinstance(self.context, dict) else None
            try:
                asset_url = request.build_absolute_uri(asset.file.url) if request else asset.file.url
            except ValueError:
                asset_url = asset.file.url
            if not ret.get('image'):
                ret['image'] = asset_url
            ret['media_asset_details'] = {
                'id': asset.id,
                'title': asset.title,
                'file_url': asset_url,
            }
        else:
            ret['media_asset_details'] = None
        return ret
