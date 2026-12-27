from django.conf import settings
from django.contrib import admin
from django.urls import path, include, re_path
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from drf_spectacular.views import SpectacularAPIView,SpectacularSwaggerView,SpectacularRedocView
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import importlib
import pkgutil

from config.security_hardening import apply_security_hardening
apply_security_hardening()

_CHOICES_CACHE = {}


def dynamic_choices_view(request, choice_name):
    if choice_name in _CHOICES_CACHE:
        cached = _CHOICES_CACHE[choice_name]
        if cached is None:
            return JsonResponse({"error": "Not found"}, status=404)
        return JsonResponse({"data": cached})

    import OpenSoftCoreV41
    import academic.choices as academic_choices_pkg

    packages_to_scan = [
        (academic_choices_pkg, False),
        (OpenSoftCoreV41, True),
    ]
    for pkg, suffix_only in packages_to_scan:
        for _importer, modname, _ispkg in pkgutil.walk_packages(
            pkg.__path__, pkg.__name__ + '.', onerror=lambda n: None
        ):
            if suffix_only and not modname.endswith('.choices'):
                continue
            try:
                module = importlib.import_module(modname)
                if hasattr(module, choice_name):
                    choice_class = getattr(module, choice_name)
                    if hasattr(choice_class, 'choices'):
                        choices = [
                            {
                                "id": item[0],
                                "name": str(item[1]),
                                "name_ar": str(item[1]),
                                "name_en": str(item[1]),
                            }
                            for item in choice_class.choices
                        ]
                        _CHOICES_CACHE[choice_name] = choices
                        return JsonResponse({"data": choices})
            except Exception:
                continue
    _CHOICES_CACHE[choice_name] = None
    return JsonResponse({"error": "Not found"}, status=404)

_DOC_PERMISSIONS = (
    (permissions.AllowAny,)
    if settings.DEBUG
    else (permissions.IsAuthenticated, permissions.IsAdminUser)
)

schema_view = get_schema_view(
    openapi.Info(
        title="User API",
        default_version='v1',
        description="API Documentation using Swagger (OpenAPI) & Django REST Framework",
        contact=openapi.Contact(email="support@example.com"),
        license=openapi.License(name="MIT"),
    ),
    public=settings.DEBUG,
    permission_classes=_DOC_PERMISSIONS,
)

from academic.apis.common.GetCurrentYearAPIView import GetCurrentYearAPIView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('get-header/', GetCurrentYearAPIView.as_view(), name='get-current-year'),



    # Swagger UI
    re_path(r'^swagger(?P<format>\.json|\.yaml)$', schema_view.without_ui(cache_timeout=0), name='schema-json'),
    path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),


    path('api/schema-s/', SpectacularAPIView.as_view(permission_classes=list(_DOC_PERMISSIONS)), name='schema'),
    path('api/schema/swagger-ui-s/', SpectacularSwaggerView.as_view(url_name='schema', permission_classes=list(_DOC_PERMISSIONS)), name='swagger-ui'),
    path('api/schema/redoc-ss/', SpectacularRedocView.as_view(url_name='schema', permission_classes=list(_DOC_PERMISSIONS)), name='redoc'),

    path('choices/<str:choice_name>/', dynamic_choices_view),
]

@csrf_exempt
def safe_generalization_counts_view(request):
    try:
        from OpenSoftCoreV41.advanced_chat.apis.Generalization import GeneralizationMVS
        view = GeneralizationMVS.as_view({'get': 'counts'})
        return view(request)
    except Exception:
        return JsonResponse({'sent': 0, 'inbox': 0, 'unread': 0})

@csrf_exempt
def safe_generalization_list_view(request):
    try:
        from OpenSoftCoreV41.advanced_chat.apis.Generalization import GeneralizationMVS
        view = GeneralizationMVS.as_view({'get': 'list'})
        return view(request)
    except Exception:
        return JsonResponse({'results': [], 'count': 0})

urlpatterns += [
    path('chat/generalizations/counts/', safe_generalization_counts_view, name='safe_generalization_counts'),
    path('chat/generalizations/', safe_generalization_list_view, name='safe_generalization_list'),
]

from config.views import protected_media_view

urlpatterns += [
    re_path(r'^media/(?P<path>.*)$', protected_media_view, name='protected_media'),
]

from .imports.viewmodel_core import urlpatterns_core
urlpatterns += urlpatterns_core

from OpenSoftCoreV41.usermanager.apis.SecureTokenRefresh import SecureTokenRefreshView

urlpatterns += [
    path('auth/token/refresh/', SecureTokenRefreshView.as_view(), name='token_refresh_slash'),
    path('api/academic/', include('academic.urls')),
    path('api/bank/', include('bank.urls')),
    path('api/exams/', include('exams.urls')),
    path('api/omr/', include('omr.urls')),
    path('api/submissions/', include('submissions.urls')),
    path('api/results/', include('submissions.results_urls')),
    path('api/templates-engine/', include('templates_engine.urls')),
    path('api/templates/', include('templates_engine.urls')),
    path('api/common/', include('OpenSoftCoreV41.common.urls')),
]

