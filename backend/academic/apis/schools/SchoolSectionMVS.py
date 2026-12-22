from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.schools.SchoolSection import SchoolSection
from academic.serializers.schools.SchoolSection import SchoolSectionSerializer


class SchoolSectionMVS(AllMVS):
    queryset = SchoolSection.objects.all()
    serializer_class = SchoolSectionSerializer
    fields_4_search = ['name_ar', 'name_en', 'code']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update',
    ]
    filterset_fields = {'is_active': ['exact']}
