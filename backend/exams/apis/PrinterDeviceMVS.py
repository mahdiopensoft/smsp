from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response
from OpenSoftCoreV41.utils.classes.serializers import DynamicFieldsModelSerializer
from OpenSoftCoreV41.utils.helpers.exceptions.response_handler import ResponseHandler
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from OpenSoftCoreV41.utils.services.deletion_service_for_api import DeletionService

from exams.models.PrinterDevice import PrinterDevice
from exams.services.envelope_vector_pdf import render_html_to_vector_pdf
from exams.services.printing.envelope_report_and_cover_html import (
    build_printer_calibration_html,
)
from exams.services.printing.printer_transports import (
    PrinterTransportError,
    check_printer_health,
    discover_os_printers,
    dispatch_pdf_to_printer,
)


class PrinterDeviceSerializer(DynamicFieldsModelSerializer):
    connection_type_display = serializers.CharField(source="get_connection_type_display", read_only=True)
    default_track_display = serializers.CharField(source="get_default_track_display", read_only=True)
    duplex_mode_display = serializers.CharField(source="get_duplex_mode_display", read_only=True)
    last_status_display = serializers.CharField(source="get_last_status_display", read_only=True)

    def validate_name(self, value):
        cleaned = str(value or "").strip()
        if not cleaned:
            raise serializers.ValidationError("يرجى إدخال اسم الطابعة.")
        qs = PrinterDevice.objects.filter(name__iexact=cleaned, is_deleted=False)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("توجد طابعة نشطة مسجّلة بهذا الاسم مسبقاً.")
        return cleaned

    def validate(self, attrs):
        ctype = attrs.get("connection_type", getattr(self.instance, "connection_type", PrinterDevice.ConnectionType.RAW_9100))
        if ctype in (PrinterDevice.ConnectionType.RAW_9100, PrinterDevice.ConnectionType.IPP):
            host = str(attrs.get("host", getattr(self.instance, "host", "")) or "").strip()
            if not host:
                raise serializers.ValidationError({"host": "يرجى إدخال عنوان IP أو اسم المضيف للطابعة الشبكية."})
            attrs["host"] = host
        elif ctype == PrinterDevice.ConnectionType.OS_SPOOLER:
            pname = str(attrs.get("os_printer_name", getattr(self.instance, "os_printer_name", "")) or "").strip()
            if not pname:
                raise serializers.ValidationError({"os_printer_name": "يرجى اختيار اسم الطابعة المعرّفة في النظام."})
            attrs["os_printer_name"] = pname
        return attrs

    class Meta:
        model = PrinterDevice
        fields = "__all__"
        read_only_fields = ["id", "created_at", "created_by", "is_deleted", "last_checked_at"]


class PrinterDeviceMVS(AllMVS):
    """REST API لتعريف وإدارة وفحص طابعات الشبكة المحلية والطابور المباشر (/api/exams/printers/)."""

    queryset = PrinterDevice.objects.all()
    serializer_class = PrinterDeviceSerializer
    enable_actions = [
        "all", "select", "list", "second_list", "filter", "filter_paginate",
        "create", "update", "destroy", "retrieve", "partial_update", "disactive", "restore",
    ]

    def get_queryset(self):
        qs = PrinterDevice.objects.filter(is_deleted=False)
        active_only = self.request.query_params.get("active_only")
        if active_only in ("1", "true", "True"):
            qs = qs.filter(is_active=True)
        search = (self.request.query_params.get("search") or "").strip()
        if search:
            from django.db.models import Q
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(location__icontains=search)
                | Q(host__icontains=search)
                | Q(os_printer_name__icontains=search)
            )
        return qs.order_by("-is_default", "-is_active", "name")

    def list(self, request, *args, **kwargs):
        qs = self.get_queryset()
        data = self.get_serializer(qs, many=True).data
        return Response({"success": True, "count": len(data), "results": data})

    def perform_create(self, serializer):
        user = self.request.user if self.request.user.is_authenticated else None
        is_def = serializer.validated_data.get("is_default", False)
        if is_def or not PrinterDevice.objects.filter(is_deleted=False).exists():
            PrinterDevice.objects.filter(is_deleted=False).update(is_default=False)
            is_def = True
        serializer.save(created_by=user, is_default=is_def)

    def perform_update(self, serializer):
        if serializer.validated_data.get("is_default", False):
            PrinterDevice.objects.filter(is_deleted=False).exclude(pk=serializer.instance.pk).update(is_default=False)
        serializer.save()

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.is_default:
            other = PrinterDevice.objects.filter(is_deleted=False).exclude(pk=instance.pk).first()
            if other:
                other.is_default = True
                other.save(update_fields=["is_default"])
            instance.is_default = False
            instance.save(update_fields=["is_default"])
        result = DeletionService.delete_single_object(
            queryset=PrinterDevice.objects.all_objects(),
            obj_id=instance.pk,
            force_delete=True,
        )
        return ResponseHandler._create_response(
            data=result["data"],
            status_code=result["status"],
            success=result["status"] == status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"], url_path="set-default")
    def set_default(self, request, pk=None):
        printer = self.get_object()
        PrinterDevice.objects.filter(is_deleted=False).exclude(pk=printer.pk).update(is_default=False)
        printer.is_default = True
        printer.save(update_fields=["is_default"])
        return Response({
            "success": True,
            "message": f"تم تعيين «{printer.name}» كطابعة افتراضية.",
            "data": self.get_serializer(printer).data,
        })

    @action(detail=False, methods=["get"], url_path="discover-local")
    def discover_local(self, request):
        printers = discover_os_printers()
        return Response({"success": True, "count": len(printers), "printers": printers})

    @action(detail=True, methods=["post"], url_path="test-connection")
    def test_connection(self, request, pk=None):
        printer = self.get_object()
        health = check_printer_health(printer)
        printer.last_status = health["status"]
        printer.last_status_message = health["message"][:300]
        printer.last_checked_at = timezone.now()
        printer.save(update_fields=["last_status", "last_status_message", "last_checked_at"])
        code = status.HTTP_200_OK if health["online"] else status.HTTP_502_BAD_GATEWAY
        return Response({
            "success": bool(health["online"]),
            "message": health["message"],
            "health": health,
            "data": self.get_serializer(printer).data,
        }, status=code)

    @action(detail=True, methods=["post"], url_path="print-test-page")
    def print_test_page(self, request, pk=None):
        printer = self.get_object()
        try:
            cal_html = build_printer_calibration_html(printer)
            pdf_bytes = render_html_to_vector_pdf(cal_html, "", f"test_printer_{printer.id}", 210.0, 297.0, use_cache=False)
            res = dispatch_pdf_to_printer(printer, pdf_bytes, job_name=f"SMSP_TEST_{printer.id}", paper_size="A4")
            printer.last_status = PrinterDevice.HealthStatus.ONLINE
            printer.last_status_message = f"تم إرسال صفحة الاختبار بنجاح ({res.get('elapsed_ms', 0)}ms)"
            printer.last_checked_at = timezone.now()
            printer.save(update_fields=["last_status", "last_status_message", "last_checked_at"])
            return Response({
                "success": True,
                "message": f"أُرسلت صفحة الاختبار بنجاح إلى الطابعة «{printer.name}».",
                "dispatch": res,
                "data": self.get_serializer(printer).data,
            })
        except PrinterTransportError as pt_exc:
            printer.last_status = PrinterDevice.HealthStatus.ERROR
            printer.last_status_message = pt_exc.message[:300]
            printer.last_checked_at = timezone.now()
            printer.save(update_fields=["last_status", "last_status_message", "last_checked_at"])
            return Response({
                "success": False,
                "code": pt_exc.code,
                "message": pt_exc.message,
            }, status=status.HTTP_502_BAD_GATEWAY)
        except Exception as exc:
            return Response({
                "success": False,
                "code": "CALIBRATION_RENDER_FAILED",
                "message": f"تعذّر تجهيز صفحة الاختبار: {exc}",
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
