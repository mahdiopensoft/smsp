from rest_framework import permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet

from bank.services.dashboard_service import get_dashboard_summary


class DashboardMVS(ViewSet):
    """
    Main Dashboard Metrics & Aggregations ViewSet.
    Endpoint: /api/bank/dashboard/summary/
    """

    permission_classes = [permissions.IsAuthenticated]

    def list(self, request):
        return self._build_response(request)

    @action(detail=False, methods=["get"], url_path="summary")
    def summary(self, request):
        return self._build_response(request)

    def _build_response(self, request):
        period = request.query_params.get("period", "month")
        institution_type = request.query_params.get("institution_type", "all")
        return Response(
            get_dashboard_summary(
                request.user,
                period=period,
                institution_type=institution_type,
            )
        )
