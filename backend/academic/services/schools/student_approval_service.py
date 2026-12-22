"""Business logic for Student Quick-Update, Class Documents, Readiness, and Approval (Control Parity)."""
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from academic.models.schools.SchoolClassDocument import SchoolClassDocument
from academic.models.schools.StudentDocument import StudentDocument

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
    'fk_religion': 'religion_fk_id',
    'religion_fk': 'religion_fk_id',
    'fk_section': 'fk_section_id',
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
        'section_id': student.fk_section_id,
        'section_name': student.fk_section.name_ar if getattr(student, 'fk_section', None) else None,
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
            'fk_religion': student.religion_fk_id,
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


def apply_student_quick_update(student, data, files, request=None):
    with transaction.atomic():
        update_fields = []
        for req_key, attr in SCALAR_FIELD_MAP.items():
            if req_key not in data:
                continue
            val = data.get(req_key)
            if val == '':
                val = None
            if attr.endswith('_id') and val is not None:
                val = int(val)
            if req_key == 'gender' and val is not None:
                val = int(val)
            if req_key == 'name_ar' and not (val and str(val).strip()):
                raise ValidationError({'name_ar': 'اسم الطالب بالعربية حقل إلزامي.'})
            setattr(student, attr, val)
            if attr not in update_fields:
                update_fields.append(attr)

        if 'student_image' in files:
            _validate_file_size(files['student_image'], MAX_PHOTO_BYTES, 'student_image')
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
            _validate_file_size(files['registration_form'], MAX_FORM_BYTES, 'registration_form')
            student.registration_form = files['registration_form']
            update_fields.append('registration_form')
        elif _to_bool(data.get('remove_registration_form', False)):
            if student.registration_form:
                student.registration_form.delete(save=False)
            student.registration_form = None
            update_fields.append('registration_form')

        if update_fields:
            student.save(update_fields=list(dict.fromkeys(update_fields)))

        raw_doc_id = data.get('class_document_id')
        if raw_doc_id not in (None, ''):
            class_doc = SchoolClassDocument.objects.filter(id=int(raw_doc_id), is_deleted=False).first()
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
                sdoc.issuer = (data.get('document_issuer') or '').strip() or None
                doc_updates.append('issuer')
            if 'document_released_date' in data:
                sdoc.released_date = data.get('document_released_date') or None
                doc_updates.append('released_date')
            if 'document_image' in files:
                _validate_file_size(files['document_image'], MAX_FORM_BYTES, 'document_image')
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
