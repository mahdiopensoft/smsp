from django.db.models import Q
from rest_framework import permissions


class IsControlOfficer(permissions.BasePermission):
    """
    Enforces that the user is authenticated and authorized to view/dispatch/cancel
    grades in the Exam Gradebook and Control Management screens.
    Respects superusers, authorized user types, control groups, and explicit
    GroupScreenPermission grants for ExamGradebookMVS / omr-gradebook.
    """
    ALLOWED_USER_TYPES = (
        'موظف', 'مدرس', 'كنترول', 'إدارة', 'أكاديمي',
        'محكّم علمي', 'مشغّل تصحيح آلي', 'مشغّل اختبارات ومطبعة',
    )

    def has_permission(self, request, view):
        user = getattr(request, 'user', None)
        if not (user and user.is_authenticated):
            return False
        if user.is_staff or user.is_superuser:
            return True
        user_type = getattr(user, 'fk_user_type', None)
        if user_type and getattr(user_type, 'name_ar', None) in self.ALLOWED_USER_TYPES:
            return True
        if user.groups.filter(
            Q(name_en__icontains='control') | Q(name_ar__icontains='كنترول') | Q(name_ar__icontains='control')
        ).exists():
            return True
        group_ids = list(user.groups.filter(is_active=True).values_list('id', flat=True))
        if group_ids:
            from OpenSoftCoreV41.screens.models.screen import GroupScreenPermission
            if GroupScreenPermission.objects.filter(
                group_id__in=group_ids,
                fk_screen_permission__fk_screen__path='omr-gradebook',
            ).exists():
                return True
        return False
