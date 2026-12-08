from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.choices.common_choices import IdentifyTypeChoice
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class Guardian(BaseSyncModel):
    """
    بيانات ولي أمر الطالب (مقابل school.Guardian في نظام الكنترول).
    """
    ex_id = models.CharField(max_length=100, null=True, blank=True, db_index=True, verbose_name=_("المعرف الخارجي"))
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name='guardian_profiles',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("حساب المستخدم"),
    )
    name = models.CharField(max_length=150, db_index=True, verbose_name=_("اسم ولي الأمر"))
    identity_type = models.PositiveSmallIntegerField(
        choices=IdentifyTypeChoice.choices,
        null=True,
        blank=True,
        verbose_name=_("نوع الهوية"),
    )
    identity_number = models.CharField(max_length=100, null=True, blank=True, db_index=True, verbose_name=_("رقم الهوية"))
    identity_image = models.ImageField(
        upload_to='guardians/identities/',
        null=True,
        blank=True,
        max_length=255,
        verbose_name=_("صورة الهوية"),
    )
    phone_number = models.CharField(max_length=30, null=True, blank=True, db_index=True, verbose_name=_("رقم الهاتف"))
    home_number = models.CharField(max_length=30, null=True, blank=True, verbose_name=_("رقم المنزل"))
    job = models.CharField(max_length=150, null=True, blank=True, verbose_name=_("الوظيفة"))
    address = models.CharField(max_length=255, null=True, blank=True, verbose_name=_("العنوان"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'academic_guardian'
        ordering = ['id']
        verbose_name = _("ولي أمر")
        verbose_name_plural = _("أولياء الأمور")
        constraints = [
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_guardian_control_id_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['ex_id'],
                condition=Q(is_deleted=False, ex_id__isnull=False) & ~Q(ex_id=''),
                name='unique_guardian_ex_id_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['identity_number'],
                condition=Q(is_deleted=False, identity_number__isnull=False) & ~Q(identity_number=''),
                name='unique_guardian_identity_number_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['phone_number'],
                condition=Q(is_deleted=False, phone_number__isnull=False) & ~Q(phone_number=''),
                name='unique_guardian_phone_number_no_deleted',
            ),
        ]

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لولي أمر آخر."))
        validate_unique_sync_field(self, 'ex_id', _("المعرف الخارجي مسجل مسبقاً لولي أمر آخر."))
        validate_unique_sync_field(self, 'identity_number', _("رقم الهوية مسجل مسبقاً لولي أمر آخر."))
        validate_unique_sync_field(self, 'phone_number', _("رقم الهاتف مسجل مسبقاً لولي أمر آخر."))

    def __str__(self):
        return self.name
