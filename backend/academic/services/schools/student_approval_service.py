"""Business logic for Student Quick-Update, Class Documents, Readiness, and Approval (Control Parity)."""
from datetime import date
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from academic.models.common.Student import Student
from academic.models.schools.SchoolClassDocument import SchoolClassDocument
from academic.models.schools.StudentDocument import StudentDocument
from academic.services.common.student_duplication_service import validate_student_triple_identity
from academic.validators import (
    normalize_optional_str,
    validate_arabic_person_name,
    validate_arabic_text,
    validate_english_text,
    validate_phone_number,
    validate_strict_int,
    validate_student_birthdate,
    validate_uploaded_file,
)

MAX_PHOTO_BYTES = 2 * 1024 * 1024
MAX_FORM_BYTES = 5 * 1024 * 1024

SCALAR_FIELD_MAP = {
    'name_ar': 'name_ar',
    'name_en': 'name_en',
    'gender': 'gender',
    'birthdate': 'birthdate',
    'birth_place': 'birth_place',
    'fk_directorate': 'directorate_id',
    'directorate': 'directorate_id',
    'fk_country': 'country_id',
    'country': 'country_id',
    'fk_governorate': 'governorate_id',
    'governorate': 'governorate_id',
    'nationality': 'nationality_id',
    'religion': 'religion',
    'phone_number': 'phone_number',
    'home_number': 'home_number',
    'address': 'address',
}


def _file_url(file_field, request=None):
    if not file_field:
        return None
    try:
        url = file_field.url
    except ValueError:
        return None
    return request.build_absolute_uri(url) if request else url


def _applicable_class_documents(student):
    qs = SchoolClassDocument.objects.filter(is_deleted=False, is_active=True)
    if student.class_track_id:
        qs = qs.filter(Q(class_track_id=student.class_track_id) | Q(class_track__isnull=True))
    else:
        qs = qs.filter(class_track__isnull=True)
    return list(qs.order_by('order', 'id'))


def compute_student_readiness(student, class_docs=None, student_docs_map=None):
    blockers = []
    if not (student.name_ar and student.name_ar.strip()):
        blockers.append('الاسم بالعربية مفقود')
    if not student.gender:
        blockers.append('الجنس غير محدد')
    if not student.birthdate:
        blockers.append('تاريخ الميلاد مفقود')
    if not student.nationality_id:
        blockers.append('الجنسية غير محددة')
    if not student.organization_id:
        blockers.append('المدرسة / المؤسسة غير محددة')

    docs = class_docs if class_docs is not None else _applicable_class_documents(student)
    if student_docs_map is None:
        student_docs_map = {
            sd.class_document_id: sd
            for sd in StudentDocument.objects.filter(student_id=student.id, is_deleted=False)
        }
    for cdoc in docs:
        if cdoc.is_required:
            sdoc = student_docs_map.get(cdoc.id)
            if not sdoc or not sdoc.acquired:
                blockers.append(f'الوثيقة الإلزامية غير مستلمة: {cdoc.document_name}')
    return {'is_ready_for_approval': len(blockers) == 0, 'blockers': blockers}


def serialize_student_approval_detail(student, request=None):
    class_docs = _applicable_class_documents(student)
    sdoc_map = {
        sd.class_document_id: sd
        for sd in StudentDocument.objects.filter(student_id=student.id, is_deleted=False)
    }
    readiness = compute_student_readiness(student, class_docs, sdoc_map)
    doc_items = []
    for cdoc in class_docs:
        sd = sdoc_map.get(cdoc.id)
        doc_items.append({
            'class_document_id': cdoc.id,
            'document_name': cdoc.document_name,
            'is_required': cdoc.is_required,
            'acquired': bool(sd.acquired) if sd else False,
            'issuer': sd.issuer if sd else '',
            'released_date': sd.released_date.isoformat() if (sd and sd.released_date) else None,
            'image_url': _file_url(sd.document_image, request) if sd else None,
        })

    birth_gov_id = student.governorate_id or (
        student.directorate.fk_governorate_id if getattr(student, 'directorate', None) else None
    )
    return {
        'id': student.id,
        'student_class_id': student.id,
        'name_ar': student.name_ar or '',
        'name_en': student.name_en or '',
        'gender': student.gender,
        'birthdate': student.birthdate.isoformat() if student.birthdate else None,
        'birth_place': student.birth_place or '',
        'birth_governorate_id': birth_gov_id,
        'birth_directorate_id': student.directorate_id,
        'fk_directorate': student.directorate_id,
        'school_name': student.organization.name_ar if getattr(student, 'organization', None) else None,
        'class_name': student.class_track.full_name if getattr(student, 'class_track', None) else None,
        'photo_url': _file_url(student.student_image, request),
        'registration_form_url': _file_url(student.registration_form, request),
        'is_approved': bool(student.is_approved),
        'approved_at': student.approved_at.isoformat() if student.approved_at else None,
        'is_ready_for_approval': readiness['is_ready_for_approval'],
        'blockers': readiness['blockers'],
        'student_profile': {
            'fk_country': student.country_id,
            'birth_governorate_id': birth_gov_id,
            'fk_directorate': student.directorate_id,
            'nationality_id': student.nationality_id,
            'religion': student.religion or '',
            'phone_number': student.phone_number or '',
            'home_number': student.home_number or '',
            'address': student.address or '',
        },
        'documents': {'items': doc_items},
    }


def _to_bool(val):
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in ('true', '1', 'yes', 'on')


def _validate_file_size(fobj, max_bytes, label):
    if fobj and getattr(fobj, 'size', 0) > max_bytes:
        limit_mb = max_bytes // (1024 * 1024)
        raise ValidationError({label: f'حجم الملف يتجاوز الحد المسموح ({limit_mb}MB).'})


def _validate_quick_scalar(req_key, attr, val):
    """Validate and normalize a single quick-update scalar field."""
    if isinstance(val, str):
        val = normalize_optional_str(val)
    if req_key == 'name_ar':
        val = validate_arabic_person_name(val, label="اسم الطالب (عربي)", required=True, min_words=4)
        if len(val) > 150:
            raise ValidationError({'name_ar': 'اسم الطالب يجب ألا يتجاوز 150 حرفاً.'})
        return val
    if req_key == 'name_en':
        val = validate_english_text(val, label="اسم الطالب (إنجليزي)", required=False)
        if val and len(val) > 150:
            raise ValidationError({'name_en': 'الاسم الإنجليزي يجب ألا يتجاوز 150 حرفاً.'})
        return val
    if req_key == 'gender':
        g = validate_strict_int(val, label="الجنس", min_value=1, max_value=2, allow_null=False)
        if g not in Student.GenderChoices.values:
            raise ValidationError({'gender': 'قيمة الجنس غير صحيحة (ذكر أو أنثى فقط).'})
        return g
    if req_key == 'birthdate':
        return validate_student_birthdate(val)
    if req_key == 'birth_place':
        val = validate_arabic_text(val, label="مكان الميلاد", required=False, min_arabic_chars=2)
        if val and len(val) > 100:
            raise ValidationError({'birth_place': 'مكان الميلاد يجب ألا يتجاوز 100 حرف.'})
        return val
    if req_key == 'religion':
        val = validate_arabic_person_name(val, label="الديانة", required=False, min_words=1)
        if val and len(val) > 50:
            raise ValidationError({'religion': 'الديانة يجب ألا تتجاوز 50 حرفاً.'})
        return val
    if req_key in ('phone_number', 'home_number'):
        lbl = 'رقم الهاتف' if req_key == 'phone_number' else 'رقم المنزل'
        return validate_phone_number(val, label=lbl)
    if req_key == 'address':
        if val and len(val) > 255:
            raise ValidationError({'address': 'العنوان يجب ألا يتجاوز 255 حرفاً.'})
        return val
    if attr.endswith('_id') and val is not None:
        return validate_strict_int(val, label=req_key, min_value=1, allow_null=True)
    return val


def apply_student_quick_update(student, data, files, request=None):
    with transaction.atomic():
        update_fields = []
        for req_key, attr in SCALAR_FIELD_MAP.items():
            if req_key not in data:
                continue
            try:
                val = _validate_quick_scalar(req_key, attr, data.get(req_key))
            except ValidationError as exc:
                detail = exc.detail
                raise ValidationError(detail if isinstance(detail, dict) else {req_key: detail})
            setattr(student, attr, val)
            if attr not in update_fields:
                update_fields.append(attr)

        # Verify geographic consistency when governorate & directorate are both set
        if student.governorate_id and student.directorate_id:
            from OpenSoftCoreV41.common.models.Directorate import Directorate
            dir_gov = Directorate.objects.filter(id=student.directorate_id).values_list('fk_governorate_id', flat=True).first()
            if dir_gov and dir_gov != student.governorate_id:
                raise ValidationError({'directorate': 'المديرية المختارة لا تتبع المحافظة المحددة.'})

        if 'student_image' in files:
            validate_uploaded_file(files['student_image'], label="صورة الطالب", max_mb=2, allowed_exts=(".jpg", ".jpeg", ".png", ".webp"))
            student.student_image = files['student_image']
            update_fields.append('student_image')
        elif _to_bool(data.get('remove_student_image', False)):
            if student.is_approved:
                raise ValidationError({'student_image': 'لا يمكن حذف الصورة الشخصية لطالب معتمد.'})
            if student.student_image:
                student.student_image.delete(save=False)
            student.student_image = None
            update_fields.append('student_image')

        if 'registration_form' in files:
            validate_uploaded_file(files['registration_form'], label="استمارة التقدم", max_mb=5, allowed_exts=(".pdf", ".jpg", ".jpeg", ".png"))
            student.registration_form = files['registration_form']
            update_fields.append('registration_form')
        elif _to_bool(data.get('remove_registration_form', False)):
            if student.registration_form:
                student.registration_form.delete(save=False)
            student.registration_form = None
            update_fields.append('registration_form')

        if update_fields:
            try:
                validate_student_triple_identity(
                    Student, student.name_ar, student.directorate_id, student.birthdate, exclude_pk=student.pk
                )
            except DjangoValidationError as exc:
                raise ValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)
            student.save(update_fields=list(dict.fromkeys(update_fields)))

        parsed_issuer = None
        if 'document_issuer' in data:
            parsed_issuer = normalize_optional_str(data.get('document_issuer'))
            if parsed_issuer and len(parsed_issuer) > 150:
                raise ValidationError({'document_issuer': 'جهة الإصدار يجب ألا تتجاوز 150 حرفاً.'})

        parsed_rel_dt = None
        if 'document_released_date' in data:
            raw_rel = normalize_optional_str(data.get('document_released_date'))
            if raw_rel:
                try:
                    parsed_rel_dt = date.fromisoformat(raw_rel[:10])
                except ValueError:
                    raise ValidationError({'document_released_date': 'صيغة تاريخ الإصدار غير صحيحة.'})
                if parsed_rel_dt > date.today():
                    raise ValidationError({'document_released_date': 'تاريخ إصدار الوثيقة لا يمكن أن يكون في المستقبل.'})

        raw_doc_id = data.get('class_document_id')
        if raw_doc_id not in (None, ''):
            doc_pk = validate_strict_int(raw_doc_id, label="الوثيقة الصفية", min_value=1, allow_null=False)
            class_doc = SchoolClassDocument.objects.filter(id=doc_pk, is_deleted=False).first()
            if not class_doc:
                raise ValidationError({'class_document_id': 'الوثيقة الصفية المحددة غير موجودة.'})
            sdoc, _ = StudentDocument.objects.get_or_create(
                student_id=student.id,
                class_document_id=class_doc.id,
                defaults={'is_deleted': False},
            )
            doc_updates = []
            if 'document_acquired' in data:
                sdoc.acquired = _to_bool(data.get('document_acquired'))
                doc_updates.append('acquired')
            if 'document_issuer' in data:
                sdoc.issuer = parsed_issuer
                doc_updates.append('issuer')
            if 'document_released_date' in data:
                sdoc.released_date = parsed_rel_dt
                doc_updates.append('released_date')
            if 'document_image' in files:
                validate_uploaded_file(files['document_image'], label="صورة الوثيقة", max_mb=5, allowed_exts=(".pdf", ".jpg", ".jpeg", ".png"))
                sdoc.document_image = files['document_image']
                doc_updates.append('document_image')
            if doc_updates:
                sdoc.save(update_fields=doc_updates)

    student.refresh_from_db()
    return serialize_student_approval_detail(student, request=request)


def approve_student_record(student, user, request=None):
    readiness = compute_student_readiness(student)
    if not readiness['is_ready_for_approval']:
        raise ValidationError({
            'detail': 'لا يمكن اعتماد الطالب قبل استيفاء النواقص التالية: ' + '، '.join(readiness['blockers']),
            'blockers': readiness['blockers'],
        })
    student.is_approved = True
    student.approved_at = timezone.now()
    student.approved_by = user if (user and user.is_authenticated) else None
    student.save(update_fields=['is_approved', 'approved_at', 'approved_by'])
    student.refresh_from_db()
    return serialize_student_approval_detail(student, request=request)
