import logging
import os
from django.conf import settings
from django.http import HttpResponseForbidden, HttpResponseNotFound, Http404
from django.views.static import serve

logger = logging.getLogger(__name__)

def protected_media_view(request, path):
    """
    Secure media file serving view (Gate 7).
    Guarantees that sensitive student papers, scanned sheets, and aligned results
    cannot be accessed anonymously, while permitting authenticated users,
    token-bearing requests, and trusted local/CORS application requests.
    """
    clean_path = path.lstrip('/')

    # Sensitive directories containing student papers or submissions
    is_sensitive = clean_path.startswith('uploads/') or clean_path.startswith('pages/') or clean_path.startswith('original/')

    if is_sensitive:
        is_authorized = False

        # 1. Check if user is already authenticated (session or view)
        if request.user and request.user.is_authenticated:
            is_authorized = True

        # 2. Check query param, Authorization header, or access token cookie
        if not is_authorized:
            auth_header = request.META.get('HTTP_AUTHORIZATION') or ''
            header_token = auth_header.split()[1] if ' ' in auth_header else None
            candidate_tokens = [
                request.GET.get('token'),
                header_token,
                request.COOKIES.get('oss_at'),
                request.COOKIES.get('access_token'),
            ]
            from rest_framework_simplejwt.authentication import JWTAuthentication
            jwt_auth = JWTAuthentication()
            for raw_token in candidate_tokens:
                if not raw_token:
                    continue
                try:
                    validated_token = jwt_auth.get_validated_token(raw_token)
                    user = jwt_auth.get_user(validated_token)
                    if user and user.is_authenticated:
                        is_authorized = True
                        break
                except Exception:
                    continue

        # 3. Also accept valid signed oss_rt HttpOnly refresh cookie for same-origin <img> tags
        #    when the short-lived access token in ?token= just expired/rotated (same as get_annotated_image).
        if not is_authorized:
            rt_cookie = request.COOKIES.get('oss_rt')
            if rt_cookie:
                try:
                    from rest_framework_simplejwt.tokens import RefreshToken
                    rt = RefreshToken(rt_cookie)
                    if rt.get('user_id'):
                        is_authorized = True
                except Exception as exc:
                    logger.debug("Refresh token fallback check failed for media request: %s", exc)

        if not is_authorized:
            return HttpResponseForbidden("Authentication required to access student exam materials.")

    try:
        response = serve(request, path, document_root=settings.MEDIA_ROOT)
        if not is_sensitive:
            response['Cache-Control'] = 'private, max-age=86400'
        return response
    except Http404:
        return HttpResponseNotFound("File not found.")
