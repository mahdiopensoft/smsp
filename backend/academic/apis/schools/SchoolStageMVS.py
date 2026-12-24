from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response
from OpenSoftCoreV41.utils.helpers.exceptions.response_handler import ResponseHandler
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.choices.school_choices import get_stage_choices_payload, normalize_stage_value
from academic.models.schools.SchoolLevel import SchoolLevel
from academic.serializers.schools.SchoolLevel import SchoolLevelSerializer


class SchoolStageMVS(AllMVS):
    """
    Read-only ViewSet serving fixed ClassPhaseChoice stages (1=أساسي, 2=إعدادي, 3=ثانوي)
    to match Control without maintaining a separate database table.
    """
    queryset = SchoolLevel.objects.none()
    serializer_class = SchoolLevelSerializer

    def _filtered_items(self, request):
        items = get_stage_choices_payload()
        is_active = request.query_params.get('is_active')
        if is_active in [False, 'false', 'False', 0, '0']:
            return []
        search = (request.query_params.get('search') or '').strip().lower()
        if search:
            items = [
                item for item in items
                if search in item['name_ar'].lower()
                or search in item['name_en'].lower()
                or search == item['code']
            ]
        return items

    def list(self, request):
        items = self._filtered_items(request)
        if request.query_params.get('hasPagination') in ['true', 'True', '1', True]:
            count = len(items)
            return Response({
                'results': items,
                'count': count,
                'pagination': {
                    'count': count,
                    'current_page': 1,
                    'num_pages': 1 if count else 0,
                    'page_size': 10,
                    'links': {'next': None, 'previous': None},
                },
            })
        return Response({'results': items, 'count': len(items)})

    def retrieve(self, request, pk=None):
        val = normalize_stage_value(pk)
        for item in get_stage_choices_payload():
            if item['id'] == val:
                return Response(item)
        return Response({'detail': 'غير موجود.'}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=False, methods=['get'], url_path='all', url_name='all')
    def all(self, request):
        return ResponseHandler.success(data=self._filtered_items(request))

    @action(detail=False, methods=['get'], url_path='select', url_name='select')
    def select(self, request):
        items = [{'id': item['id'], 'name_ar': item['name_ar']} for item in self._filtered_items(request)]
        return ResponseHandler.success(data=items)


EducationalStageMVS = SchoolStageMVS
