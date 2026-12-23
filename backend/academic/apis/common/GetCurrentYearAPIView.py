from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from OpenSoftCoreV41.utils.helpers.exceptions.response_handler import ResponseHandler

from academic.models.common.AcademicYear import AcademicYear


class GetCurrentYearAPIView(APIView):
    """Returns sidebar header context (organization_name + current academic year)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        year_obj = (
            AcademicYear.objects.filter(is_current=True, is_deleted=False).order_by('-id').first()
            or AcademicYear.objects.filter(is_active=True, is_deleted=False).order_by('-id').first()
        )
        org = getattr(request.user, 'fk_organization', None)
        org_name = getattr(org, 'name_ar', None) or ''
        payload = {
            'id': year_obj.id if year_obj else None,
            'year': year_obj.hijri_year if year_obj else None,
            'year_m': year_obj.gregorian_year if year_obj else None,
            'organization_name': org_name,
        }
        return ResponseHandler.success(data=payload)
