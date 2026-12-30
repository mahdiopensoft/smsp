"""Validated bulk save service for SchoolClassSubject matrix operations."""
from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import PROTECT, Q
from rest_framework import serializers as drf_serializers

from academic.models.schools.SchoolClassSubject import SchoolClassSubject
from academic.models.schools.SchoolMarksSystem import SchoolMarksSystem
from academic.models.schools.SchoolSubject import SchoolSubject
from academic.models.universities.UniversityGradingSystem import UniversityGradingSystem
from academic.models.universities.UniversitySubject import UniversitySubject as Subject
from academic.validators import validate_note_length, validate_strict_int


class ClassSubjectBulkError(Exception):
    """Domain error with explicit HTTP status code for class-subject bulk operations."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _fmt_err(exc) -> str:
    detail = getattr(exc, 'detail', exc)
    if isinstance(detail, list):
        return ' '.join(str(x) for x in detail)
    if isinstance(detail, dict):
        return ' '.join(str(v[0] if isinstance(v, list) else v) for v in detail.values())
    if isinstance(exc, DjangoValidationError):
        return ' '.join(exc.messages)
    return str(detail)


def _get_class_subject_blockers(rec) -> list[str]:
    """Return Arabic descriptions of linked records that prevent unassigning/deleting."""
    blockers = []
    for rel in SchoolClassSubject._meta.related_objects:
        on_delete = getattr(rel.field.remote_field, 'on_delete', None)
        if on_delete is PROTECT or rel.name in ('school_units', 'exams', 'specification_tables'):
            cnt = rel.related_model._base_manager.filter(**{rel.field.name: rec.pk}).count()
            if cnt > 0:
                label = str(rel.related_model._meta.verbose_name_plural)
                blockers.append(f"{label} ({cnt})")
    return blockers


def _parse_optional_id(raw_val, label: str):
    if raw_val in (None, ''):
        return None
    try:
        return validate_strict_int(raw_val, label=label, min_value=1, allow_null=True)
    except drf_serializers.ValidationError as exc:
        raise ClassSubjectBulkError(_fmt_err(exc), 400)


def bulk_save_class_subjects(class_track, items) -> None:
    """Atomically validate and save SchoolClassSubject matrix rows."""
    if not isinstance(items, list):
        raise ClassSubjectBulkError("قائمة المواد (items) يجب أن تكون مصفوفة صالحة.", 400)

    with transaction.atomic():
        for idx, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                raise ClassSubjectBulkError(f"تنسيق الصف رقم ({idx}) غير صالح.", 400)

            rec_id = _parse_optional_id(item.get('id'), f"معرّف السجل في الصف ({idx})")
            is_assigned = bool(item.get('is_assigned', False))
            school_sub_id = _parse_optional_id(
                item.get('school_subject_id') or item.get('school_subject') or item.get('fk_subject'),
                f"معرّف المادة المدرسية في الصف ({idx})",
            )
            sub_id = _parse_optional_id(
                item.get('subject_id') or item.get('subject'),
                f"معرّف المادة في الصف ({idx})",
            )

            if is_assigned:
                subj_label = str(item.get('subject_name') or f"الصف ({idx})").strip()
                try:
                    min_score = validate_strict_int(
                        item.get('min_score'),
                        label=f"درجة الرسوب لمادة ({subj_label})",
                        min_value=0,
                        max_value=500,
                        allow_null=True,
                    )
                    max_score = validate_strict_int(
                        item.get('max_score'),
                        label=f"أعلى درجة لمادة ({subj_label})",
                        min_value=1,
                        max_value=500,
                        allow_null=True,
                    )
                    raw_weight = item.get('priority_weight')
                    priority_weight = (
                        1
                        if raw_weight in (None, '')
                        else validate_strict_int(
                            raw_weight,
                            label=f"وزن الرأفة لمادة ({subj_label})",
                            min_value=1,
                            max_value=100,
                            allow_null=False,
                        )
                    )
                    note = validate_note_length(
                        item.get('note'),
                        label=f"ملاحظة مادة ({subj_label})",
                        max_length=250,
                    )
                except drf_serializers.ValidationError as exc:
                    raise ClassSubjectBulkError(_fmt_err(exc), 400)

                if min_score is not None and max_score is not None and min_score >= max_score:
                    raise ClassSubjectBulkError(
                        f"درجة الرسوب ({min_score}) لمادة ({subj_label}) يجب أن تكون أقل من أعلى درجة ({max_score}).",
                        400,
                    )

                ms_id = _parse_optional_id(
                    item.get('marks_system_id') or item.get('marks_system') or item.get('fk_marks_system'),
                    f"نظام الدرجات لمادة ({subj_label})",
                )
                ms_obj = None
                if ms_id:
                    ms_obj = SchoolMarksSystem.objects.filter(id=ms_id, is_deleted=False).first()
                    if ms_obj is None:
                        raise ClassSubjectBulkError(f"نظام الدرجات المحدد لمادة ({subj_label}) غير موجود أو محذوف.", 400)

                gs_id = _parse_optional_id(
                    item.get('grading_system_id') or item.get('grading_system'),
                    f"نظام التقييم لمادة ({subj_label})",
                )
                gs_obj = None
                if gs_id:
                    gs_obj = UniversityGradingSystem.objects.filter(id=gs_id, is_deleted=False).first()
                    if gs_obj is None:
                        raise ClassSubjectBulkError(f"نظام التقييم المحدد لمادة ({subj_label}) غير موجود أو محذوف.", 400)

                school_sub_obj = SchoolSubject.objects.filter(id=school_sub_id, is_deleted=False).first() if school_sub_id else None
                sub_obj = Subject.objects.filter(id=sub_id, is_deleted=False).first() if sub_id else None

                if not school_sub_obj and sub_obj:
                    school_sub_obj = SchoolSubject.objects.filter(
                        Q(name_ar=sub_obj.name_ar) | (Q(subject_code=sub_obj.subject_code) if sub_obj.subject_code else Q(pk__isnull=True)),
                        is_deleted=False,
                    ).first()

                if not sub_obj and school_sub_obj:
                    sub_obj = Subject.objects.filter(
                        Q(name_ar=school_sub_obj.name_ar)
                        | (Q(subject_code=school_sub_obj.subject_code) if school_sub_obj.subject_code else Q(pk__isnull=True)),
                        is_deleted=False,
                    ).first()

                if not school_sub_obj and not sub_obj:
                    raise ClassSubjectBulkError(f"المادة المحددة في ({subj_label}) غير موجودة أو محذوفة.", 400)

                raw_double = item.get('requires_double_entry')
                common_fields = {
                    'min_score': min_score,
                    'max_score': max_score,
                    'added_to_total': bool(item.get('added_to_total', True)),
                    'optional': bool(item.get('optional', False)),
                    'is_core_subject': bool(item.get('is_core_subject', False)),
                    'priority_weight': priority_weight,
                    'requires_double_entry': None if raw_double in (None, '') else bool(raw_double),
                    'marks_system': ms_obj,
                    'grading_system': gs_obj,
                    'is_active': bool(item.get('is_active', item.get('active', True))),
                    'note': note,
                    'is_deleted': False,
                }

                target = SchoolClassSubject.objects.filter(id=rec_id, class_track=class_track).first() if rec_id else None
                if target is None and school_sub_obj:
                    target = SchoolClassSubject.objects.filter(class_track=class_track, school_subject=school_sub_obj).first()
                if target is None and sub_obj:
                    target = SchoolClassSubject.objects.filter(class_track=class_track, subject=sub_obj).first()

                if target is None:
                    target = SchoolClassSubject(
                        class_track=class_track,
                        school_subject=school_sub_obj,
                        subject=sub_obj,
                    )
                else:
                    if school_sub_obj:
                        target.school_subject = school_sub_obj
                    if sub_obj:
                        target.subject = sub_obj

                for field_name, field_val in common_fields.items():
                    setattr(target, field_name, field_val)
                if ms_obj and ms_obj.control_id:
                    target.marks_system_control_id = ms_obj.control_id

                try:
                    target.full_clean()
                except DjangoValidationError as exc:
                    raise ClassSubjectBulkError(_fmt_err(exc), 400)
                target.save()
            else:
                if rec_id:
                    to_remove = SchoolClassSubject.objects.select_related('school_subject', 'subject').filter(id=rec_id, class_track=class_track)
                elif school_sub_id:
                    to_remove = SchoolClassSubject.objects.select_related('school_subject', 'subject').filter(class_track=class_track, school_subject_id=school_sub_id)
                elif sub_id:
                    to_remove = SchoolClassSubject.objects.select_related('school_subject', 'subject').filter(class_track=class_track, subject_id=sub_id)
                else:
                    continue
                for rec in to_remove:
                    blockers = _get_class_subject_blockers(rec)
                    if blockers:
                        sub_name = rec.school_subject.name_ar if rec.school_subject else (rec.subject.name_ar if rec.subject else f"#{rec.id}")
                        raise ClassSubjectBulkError(
                            f"لا يمكن إلغاء إسناد مادة ({sub_name}) لارتباطها بسجلات قائمة: "
                            f"{'، '.join(blockers)}. يمكنك تعطيلها عبر إلغاء خيار «مفعّل» بدلاً من حذفها.",
                            409,
                        )
                    rec.delete()
