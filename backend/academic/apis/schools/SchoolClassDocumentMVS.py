from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.schools.SchoolClassDocument import SchoolClassDocument
from academic.serializers.schools.SchoolClassDocument import SchoolClassDocumentSerializer


class SchoolClassDocumentMVS(AllMVS):
    queryset = SchoolClassDocument.objects.select_related('class_track').all()
    serializer_class = SchoolClassDocumentSerializer
    fields_4_search = ['document_name']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'disactive', 'restore'
    ]
    filterset_fields = {'is_active': ['exact'], 'class_track': ['exact'], 'is_required': ['exact']}
