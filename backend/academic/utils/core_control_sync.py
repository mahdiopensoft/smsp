import re
import uuid
from django.db import transaction
from django.db.models import Q
from django.db.models import Q
from django.db.models import Q
from OpenSoftCoreV41.common.models.Branch import Organization
from OpenSoftCoreV41.common.models.Country import Country
from OpenSoftCoreV41.common.models.Directorate import Directorate
from OpenSoftCoreV41.common.models.Governorate import Governorate
from OpenSoftCoreV41.common.models.Region import Region

from academic.models.common.AcademicYear import AcademicYear
from academic.models.common.Student import Student
from academic.models.schools.ExamCenter import ExamCenter
from academic.models.schools.ExamCommittee import ExamCommittee
from academic.models.schools.SchoolCenterDistribution import SchoolCenterDistribution
from academic.models.schools.SchoolSection import SchoolSection
from academic.models.schools.SchoolTrack import SchoolTrack
from academic.models.schools.StudentEnrollment import StudentEnrollment
from academic.models.schools.StudentSeatAssignment import StudentSeatAssignment
from academic.utils.control_records_sync import _parse_optional_date
from academic.utils.exam_period_sync import resolve_academic_year
from academic.utils.school_class_track_sync import resolve_school_class_track
from academic.utils.school_level_sync import (
    _clean_optional_str,
    _parse_bool,
    _parse_optional_int,
    normalize_level_name,
)
from academic.utils.student_metadata_sync import sync_student_metadata


def _parse_optional_uuid(value):
    if value is None or value == '':
        return None
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value).strip())
    except (ValueError, TypeError, AttributeError):
        return None


def normalize_year_str(raw):
    """Normalize Control '1446/1445' or '1445/1446' into SMSP '1445-1446'."""
    text = _clean_optional_str(raw, max_len=50)
    if not text:
        return None
    cleaned = text.replace('/', '-').replace('\\', '-').replace(' ', '')
    m = re.match(r'^(\d{4})-(\d{4})$', cleaned)
    if m:
        y1, y2 = int(m.group(1)), int(m.group(2))
        lo, hi = (y1, y2) if y1 <= y2 else (y2, y1)
        return f"{lo}-{hi}"
    return cleaned


def _resolve_country(ex_id=None, code=None, name_ar=None):
    qs = Country.objects.filter(is_deleted=False)
    u = _parse_optional_uuid(ex_id)
    if u:
        m = qs.filter(ex_id=u).first()
        if m:
            return m, 'ex_id'
    c = _clean_optional_str(code, max_len=50)
    if c:
        m = qs.filter(code__iexact=c).first()
        if m:
            return m, 'code'
    n = _clean_optional_str(name_ar, max_len=150)
    if n:
        m = qs.filter(name_ar__iexact=n).first()
        if m:
            return m, 'name_ar'
    return None, None


def upsert_country(payload: dict):
    ex_id = _parse_optional_uuid(payload.get('ex_id'))
    code = _clean_optional_str(payload.get('code'), max_len=50)
    name_ar = _clean_optional_str(payload.get('name_ar'), max_len=150)
    name_en = _clean_optional_str(payload.get('name_en'), max_len=150)
    nat_ar = _clean_optional_str(payload.get('nationality_name_ar'), max_len=150)
    nat_en = _clean_optional_str(payload.get('nationality_name_en'), max_len=150)

    instance, matched_by = _resolve_country(ex_id=ex_id, code=code, name_ar=name_ar)
    with transaction.atomic():
        if instance is None:
            if not name_ar:
                raise ValueError("name_ar مطلوب لإنشاء الدولة")
            kwargs = {
                'name_ar': name_ar,
                'name_en': name_en or name_ar,
                'code': code or name_ar[:10],
                'nationality_name_ar': nat_ar or name_ar,
                'nationality_name_en': nat_en or name_en or name_ar,
            }
            if ex_id:
                kwargs['ex_id'] = ex_id
            instance = Country.objects.create(**kwargs)
            return instance, True, matched_by

        changed = False
        for attr, val in (
            ('ex_id', ex_id),
            ('code', code),
            ('name_ar', name_ar),
            ('name_en', name_en),
            ('nationality_name_ar', nat_ar),
            ('nationality_name_en', nat_en),
        ):
            if val is not None and val != '' and getattr(instance, attr, None) != val:
                setattr(instance, attr, val)
                changed = True
        if changed:
            instance.save()
        return instance, False, matched_by


def _resolve_governorate(ex_id=None, code=None, country=None, name_ar=None, name_en=None):
    qs = Governorate.objects.filter(is_deleted=False)
    u = _parse_optional_uuid(ex_id)
    if u:
        m = qs.filter(ex_id=u).first()
        if m:
            return m, 'ex_id'
    c = _clean_optional_str(code, max_len=50)
    if c:
        sub = qs.filter(fk_country=country) if country else qs
        m = sub.filter(code__iexact=c).first()
        if m:
            return m, 'code'
    n = _clean_optional_str(name_ar, max_len=150)
    if n:
        sub = qs.filter(fk_country=country) if country else qs
        m = sub.filter(name_ar__iexact=n).first()
        if m:
            return m, 'name_ar'
    ne = _clean_optional_str(name_en, max_len=150)
    if ne:
        m = qs.filter(name_en__iexact=ne).first()
        if m:
            return m, 'name_en'
    return None, None


def upsert_governorate(payload: dict):
    ex_id = _parse_optional_uuid(payload.get('ex_id'))
    code = _clean_optional_str(payload.get('code'), max_len=50)
    name_ar = _clean_optional_str(payload.get('name_ar'), max_len=150)
    name_en = _clean_optional_str(payload.get('name_en'), max_len=150)
    country, _ = _resolve_country(
        ex_id=payload.get('country_ex_id'),
        code=payload.get('country_code'),
        name_ar=payload.get('country_name_ar'),
    )
    if country is None and payload.get('fk_country'):
        cid = _parse_optional_int(payload.get('fk_country'))
        if cid:
            country = Country.objects.filter(id=cid, is_deleted=False).first()

    instance, matched_by = _resolve_governorate(ex_id=ex_id, code=code, country=country, name_ar=name_ar, name_en=name_en)
    with transaction.atomic():
        if instance is None:
            if not name_ar:
                raise ValueError("name_ar مطلوب لإنشاء المحافظة")
            kwargs = {
                'name_ar': name_ar,
                'name_en': name_en or name_ar,
                'code': code or '',
                'fk_country': country,
            }
            if ex_id:
                kwargs['ex_id'] = ex_id
            instance = Governorate.objects.create(**kwargs)
            return instance, True, matched_by

        changed = False
        for attr, val in (('ex_id', ex_id), ('code', code), ('name_ar', name_ar), ('name_en', name_en), ('fk_country', country)):
            if val is not None and val != '' and getattr(instance, attr, None) != val:
                setattr(instance, attr, val)
                changed = True
        if changed:
            instance.save()
        return instance, False, matched_by


def _resolve_directorate(ex_id=None, code=None, governorate=None, name_ar=None, name_en=None):
    qs = Directorate.objects.filter(is_deleted=False)
    u = _parse_optional_uuid(ex_id)
    if u:
        m = qs.filter(ex_id=u).first()
        if m:
            return m, 'ex_id'
    c = _clean_optional_str(code, max_len=50)
    if c:
        sub = qs.filter(fk_governorate=governorate) if governorate else qs
        m = sub.filter(code__iexact=c).first()
        if m:
            return m, 'code'
    n = _clean_optional_str(name_ar, max_len=150)
    if n:
        sub = qs.filter(fk_governorate=governorate) if governorate else qs
        m = sub.filter(name_ar__iexact=n).first()
        if m:
            return m, 'name_ar'
    ne = _clean_optional_str(name_en, max_len=150)
    if ne:
        sub = qs.filter(fk_governorate=governorate) if governorate else qs
        m = sub.filter(name_en__iexact=ne).first()
        if m:
            return m, 'name_en'
    return None, None


def upsert_directorate(payload: dict):
    ex_id = _parse_optional_uuid(payload.get('ex_id'))
    code = _clean_optional_str(payload.get('code'), max_len=50)
    name_ar = _clean_optional_str(payload.get('name_ar'), max_len=150)
    name_en = _clean_optional_str(payload.get('name_en'), max_len=150)
    gov, _ = _resolve_governorate(
        ex_id=payload.get('governorate_ex_id'),
        code=payload.get('governorate_code'),
        name_ar=payload.get('governorate_name_ar'),
    )
    if gov is None and payload.get('fk_governorate'):
        gid = _parse_optional_int(payload.get('fk_governorate'))
        if gid:
            gov = Governorate.objects.filter(id=gid, is_deleted=False).first()

    instance, matched_by = _resolve_directorate(ex_id=ex_id, code=code, governorate=gov, name_ar=name_ar, name_en=name_en)
    with transaction.atomic():
        if instance is None:
            if not name_ar:
                raise ValueError("name_ar مطلوب لإنشاء المديرية")
            kwargs = {
                'name_ar': name_ar,
                'name_en': name_en or name_ar,
                'code': (code[:10] if code else (ex_id.hex[:10] if ex_id else '')),
                'fk_governorate': gov,
            }
            if ex_id:
                kwargs['ex_id'] = ex_id
            instance = Directorate.objects.create(**kwargs)
            return instance, True, matched_by

        changed = False
        for attr, val in (('ex_id', ex_id), ('code', code), ('name_ar', name_ar), ('name_en', name_en), ('fk_governorate', gov)):
            if val is not None and val != '' and getattr(instance, attr, None) != val:
                setattr(instance, attr, val)
                changed = True
        if changed:
            instance.save()
        return instance, False, matched_by


def _resolve_region(ex_id=None, code=None, directorate=None, name_ar=None, name_en=None):
    qs = Region.objects.filter(is_deleted=False)
    u = _parse_optional_uuid(ex_id)
    if u:
        m = qs.filter(ex_id=u).first()
        if m:
            return m, 'ex_id'
    c = _clean_optional_str(code, max_len=50)
    if c:
        sub = qs.filter(fk_directorate=directorate) if directorate else qs
        m = sub.filter(code__iexact=c).first()
        if m:
            return m, 'code'
    n = _clean_optional_str(name_ar, max_len=150)
    if n:
        sub = qs.filter(fk_directorate=directorate) if directorate else qs
        m = sub.filter(name_ar__iexact=n).first()
        if m:
            return m, 'name_ar'
    ne = _clean_optional_str(name_en, max_len=150)
    if ne:
        sub = qs.filter(fk_directorate=directorate) if directorate else qs
        m = sub.filter(name_en__iexact=ne).first()
        if m:
            return m, 'name_en'
    return None, None


def upsert_region(payload: dict):
    ex_id = _parse_optional_uuid(payload.get('ex_id'))
    code = _clean_optional_str(payload.get('code'), max_len=50)
    name_ar = _clean_optional_str(payload.get('name_ar'), max_len=150)
    name_en = _clean_optional_str(payload.get('name_en'), max_len=150)
    dir_obj, _ = _resolve_directorate(
        ex_id=payload.get('directorate_ex_id'),
        code=payload.get('directorate_code'),
        name_ar=payload.get('directorate_name_ar'),
    )
    if dir_obj is None and payload.get('fk_directorate'):
        did = _parse_optional_int(payload.get('fk_directorate'))
        if did:
            dir_obj = Directorate.objects.filter(id=did, is_deleted=False).first()

    instance, matched_by = _resolve_region(ex_id=ex_id, code=code, directorate=dir_obj, name_ar=name_ar, name_en=name_en)
    with transaction.atomic():
        if instance is None:
            if not name_ar:
                raise ValueError("name_ar مطلوب لإنشاء المنطقة")
            kwargs = {
                'name_ar': name_ar,
                'name_en': name_en or name_ar,
                'code': (code[:10] if code else (ex_id.hex[:10] if ex_id else '')),
                'fk_directorate': dir_obj,
            }
            if ex_id:
                kwargs['ex_id'] = ex_id
            instance = Region.objects.create(**kwargs)
            return instance, True, matched_by

        if name_ar and dir_obj:
            conflict = Region.objects.filter(
                is_deleted=False, name_ar__iexact=name_ar, fk_directorate=dir_obj
            ).exclude(id=instance.id).first()
            if conflict is not None:
                instance = conflict

        changed = False
        for attr, val in (('ex_id', ex_id), ('code', code[:10] if code else None), ('name_ar', name_ar), ('name_en', name_en), ('fk_directorate', dir_obj)):
            if val is not None and val != '' and getattr(instance, attr, None) != val:
                setattr(instance, attr, val)
                changed = True
        if changed:
            instance.save()
        return instance, False, matched_by


def resolve_organization(ex_id=None, branch_no=None, name_ar=None, org_id=None):
    qs = Organization.objects.filter(is_deleted=False)
    u = _parse_optional_uuid(ex_id)
    if u:
        m = qs.filter(ex_id=u).first()
        if m:
            return m, 'ex_id'
    b = _clean_optional_str(branch_no, max_len=100)
    if b:
        m = qs.filter(branch_no__iexact=b).first()
        if m:
            return m, 'branch_no'
    oid = _parse_optional_int(org_id)
    if oid is not None:
        m = qs.filter(id=oid).first()
        if m:
            return m, 'id'
    n = _clean_optional_str(name_ar, max_len=255)
    if n:
        m = qs.filter(name_ar__iexact=n).first()
        if m:
            return m, 'name_ar'
    return None, None


def upsert_organization(payload: dict):
    ex_id = _parse_optional_uuid(payload.get('ex_id'))
    branch_no = _clean_optional_str(payload.get('branch_no'), max_len=100)
    name_ar = _clean_optional_str(payload.get('name_ar'), max_len=255)
    name_en = _clean_optional_str(payload.get('name_en'), max_len=255)

    parent, _ = resolve_organization(
        ex_id=payload.get('parent_ex_id') or payload.get('fk_parent_organization_ex_id'),
        branch_no=payload.get('parent_branch_no'),
    )
    country, _ = _resolve_country(ex_id=payload.get('country_ex_id'), code=payload.get('country_code'))
    gov, _ = _resolve_governorate(ex_id=payload.get('governorate_ex_id'), code=payload.get('governorate_code'))
    dir_obj, _ = _resolve_directorate(ex_id=payload.get('directorate_ex_id'), code=payload.get('directorate_code'))
    reg_obj, _ = _resolve_region(ex_id=payload.get('region_ex_id'), code=payload.get('region_code'))

    instance, matched_by = resolve_organization(ex_id=ex_id, branch_no=branch_no, name_ar=name_ar)
    scalar_fields = {
        'name_ar': name_ar,
        'name_en': name_en,
        'description': payload.get('description'),
        'company_level': _parse_optional_int(payload.get('company_level')),
        'type_of_main_system': _clean_optional_str(payload.get('type_of_main_system'), max_len=150),
        'branch_no': branch_no,
        'student_type': _parse_optional_int(payload.get('student_type')),
        'branch_type': _parse_optional_int(payload.get('branch_type')),
        'fk_parent_organization': parent,
        'fk_country': country,
        'fk_governorate': gov,
        'fk_directorate': dir_obj,
        'fk_region': reg_obj,
    }
    if ex_id:
        scalar_fields['ex_id'] = ex_id

    with transaction.atomic():
        if instance is None:
            if not name_ar:
                raise ValueError("name_ar مطلوب لإنشاء المؤسسة")
            create_data = {k: v for k, v in scalar_fields.items() if v is not None}
            instance = Organization.objects.create(**create_data)
            return instance, True, matched_by

        changed = False
        for attr, val in scalar_fields.items():
            if val is not None and val != '' and getattr(instance, attr, None) != val:
                setattr(instance, attr, val)
                changed = True
        if changed:
            instance.save()
        return instance, False, matched_by


def upsert_academic_year(payload: dict):
    control_id = _parse_optional_int(payload.get('control_id'))
    hijri = normalize_year_str(payload.get('hijri_year') or payload.get('year'))
    greg = normalize_year_str(payload.get('gregorian_year') or payload.get('year_m'))
    is_current = _parse_bool(payload.get('is_current') if 'is_current' in payload else payload.get('current_year'), default=False)
    is_closed = _parse_bool(payload.get('is_closed'), default=False)
    is_active = _parse_bool(payload.get('is_active'), default=True)

    qs = AcademicYear.objects.filter(is_deleted=False)
    instance = None
    matched_by = None
    if control_id is not None:
        instance = qs.filter(control_id=control_id).first()
        if instance:
            matched_by = 'control_id'
    if instance is None and hijri:
        instance = qs.filter(hijri_year__iexact=hijri).first()
        if instance:
            matched_by = 'hijri_year'
    if instance is None and greg:
        instance = qs.filter(gregorian_year__iexact=greg).first()
        if instance:
            matched_by = 'gregorian_year'

    with transaction.atomic():
        if instance is None:
            if not hijri or not greg:
                raise ValueError("hijri_year و gregorian_year مطلوبان لإنشاء السنة الدراسية")
            instance = AcademicYear(
                hijri_year=hijri,
                gregorian_year=greg,
                is_current=is_current,
                is_closed=is_closed,
                is_active=is_active,
                control_id=control_id,
            )
            instance.full_clean()
            instance.save()
            return instance, True, matched_by

        changed = False
        for attr, val in (('control_id', control_id), ('hijri_year', hijri), ('gregorian_year', greg)):
            if val is not None and val != '' and getattr(instance, attr) != val:
                setattr(instance, attr, val)
                changed = True
        if ('is_current' in payload or 'current_year' in payload) and instance.is_current != is_current:
            instance.is_current = is_current
            changed = True
        if 'is_closed' in payload and instance.is_closed != is_closed:
            instance.is_closed = is_closed
            changed = True
        if 'is_active' in payload and instance.is_active != is_active:
            instance.is_active = is_active
            changed = True
        if changed:
            instance.full_clean()
            instance.save()
        return instance, False, matched_by


def upsert_school_track(payload: dict):
    control_id = _parse_optional_int(payload.get('control_id'))
    code = _clean_optional_str(payload.get('code'), max_len=50)
    name_ar = _clean_optional_str(payload.get('name_ar') or payload.get('name'), max_len=150)
    name_en = _clean_optional_str(payload.get('name_en'), max_len=150)
    is_active = _parse_bool(payload.get('is_active') if 'is_active' in payload else payload.get('active'), default=True)
    note = payload.get('note')

    qs = SchoolTrack.objects.filter(is_deleted=False)
    instance = None
    matched_by = None
    if control_id is not None:
        instance = qs.filter(control_id=control_id).first()
        if instance:
            matched_by = 'control_id'
    if instance is None and code:
        instance = qs.filter(code__iexact=code).first()
        if instance:
            matched_by = 'code'
    if instance is None and name_ar:
        instance = qs.filter(name_ar__iexact=name_ar).first()
        if instance:
            matched_by = 'name_ar'
        else:
            norm = normalize_level_name(name_ar)
            for cand in qs.only('id', 'name_ar'):
                if normalize_level_name(cand.name_ar) == norm:
                    instance = cand
                    matched_by = 'name_ar'
                    break
    if instance is None and name_en:
        instance = qs.filter(name_en__iexact=name_en).first()
        if instance:
            matched_by = 'name_en'

    with transaction.atomic():
        if instance is None:
            if not name_ar:
                raise ValueError("name_ar مطلوب لإنشاء المسار")
            safe_name_en = name_en
            if safe_name_en and qs.filter(name_en__iexact=safe_name_en).exists():
                safe_name_en = f"{safe_name_en} ({code or control_id})" if (code or control_id) else None
            instance = SchoolTrack(
                name_ar=name_ar,
                name_en=safe_name_en,
                code=code,
                is_active=is_active,
                note=note,
                control_id=control_id,
            )
            instance.full_clean()
            instance.save()
            return instance, True, matched_by

        safe_name_en = name_en
        if safe_name_en and qs.filter(name_en__iexact=safe_name_en).exclude(id=instance.id).exists():
            safe_name_en = instance.name_en

        changed = False
        for attr, val in (('control_id', control_id), ('code', code), ('name_ar', name_ar), ('name_en', safe_name_en)):
            if val is not None and val != '' and getattr(instance, attr) != val:
                setattr(instance, attr, val)
                changed = True
        if ('is_active' in payload or 'active' in payload) and instance.is_active != is_active:
            instance.is_active = is_active
            changed = True
        if 'note' in payload and instance.note != note:
            instance.note = note
            changed = True
        if changed:
            instance.full_clean()
            instance.save()
        return instance, False, matched_by


def upsert_school_section(payload: dict):
    control_id = _parse_optional_int(payload.get('control_id'))
    section_code = _clean_optional_str(payload.get('section_code') or payload.get('code'), max_len=50)
    name_ar = _clean_optional_str(payload.get('name_ar') or payload.get('name'), max_len=150)
    name_en = _clean_optional_str(payload.get('name_en'), max_len=150)
    org, _ = resolve_organization(
        ex_id=payload.get('organization_ex_id'),
        branch_no=payload.get('organization_branch_no'),
        org_id=payload.get('organization') or payload.get('fk_branch'),
    )
    if org is None:
        org = Organization.objects.filter(
            is_deleted=False, fk_parent_organization__isnull=True
        ).order_by('id').first() or Organization.objects.filter(is_deleted=False).order_by('id').first()

    qs = SchoolSection.objects.filter(is_deleted=False)
    instance = None
    matched_by = None
    if control_id is not None:
        instance = qs.filter(control_id=control_id).first()
        if instance:
            matched_by = 'control_id'
    if instance is None and section_code:
        sub = qs.filter(organization=org) if org else qs
        instance = sub.filter(section_code__iexact=section_code).first()
        if instance:
            matched_by = 'section_code'
    if instance is None and name_ar:
        sub = qs.filter(organization=org) if org else qs
        instance = sub.filter(name_ar__iexact=name_ar).first()
        if instance:
            matched_by = 'name_ar'

    with transaction.atomic():
        if instance is None:
            if not name_ar:
                raise ValueError("name_ar مطلوب لإنشاء الشعبة")
            instance = SchoolSection(
                name_ar=name_ar,
                name_en=name_en,
                section_code=section_code or '',
                organization=org,
                gender=_parse_optional_int(payload.get('gender')) or 3,
                max_capacity=_parse_optional_int(payload.get('max_capacity')) or 35,
                is_active=_parse_bool(payload.get('is_active'), default=True),
                control_id=control_id,
            )
            instance.save()
            return instance, True, matched_by

        changed = False
        for attr, val in (('control_id', control_id), ('section_code', section_code), ('name_ar', name_ar), ('name_en', name_en), ('organization', org)):
            if val is not None and val != '' and getattr(instance, attr) != val:
                setattr(instance, attr, val)
                changed = True
        if changed:
            instance.save()
        return instance, False, matched_by


def upsert_exam_center(payload: dict):
    control_id = _parse_optional_int(payload.get('control_id'))
    code = _clean_optional_str(payload.get('code'), max_len=50)
    name_ar = _clean_optional_str(payload.get('name_ar') or payload.get('name'), max_len=150)
    year_obj = resolve_academic_year(
        academic_year=payload.get('academic_year'),
        year_control_id=payload.get('year_control_id') or payload.get('fk_year_control_id'),
        hijri_year=normalize_year_str(payload.get('hijri_year')),
        gregorian_year=normalize_year_str(payload.get('gregorian_year')),
    )
    org, _ = resolve_organization(
        ex_id=payload.get('organization_ex_id'),
        branch_no=payload.get('organization_branch_no'),
        org_id=payload.get('organization'),
    )
    gov, _ = _resolve_governorate(ex_id=payload.get('governorate_ex_id'), code=payload.get('governorate_code'))
    dir_obj, _ = _resolve_directorate(ex_id=payload.get('directorate_ex_id'), code=payload.get('directorate_code'))
    if gov is None and org is not None:
        gov = getattr(org, 'fk_governorate', None)
    if dir_obj is None and org is not None:
        dir_obj = getattr(org, 'fk_directorate', None)

    qs = ExamCenter.objects.filter(is_deleted=False)
    instance = None
    matched_by = None
    if control_id is not None:
        instance = qs.filter(control_id=control_id).first()
        if instance:
            matched_by = 'control_id'
    if instance is None and code and year_obj:
        instance = qs.filter(code__iexact=code, academic_year=year_obj).first()
        if instance:
            matched_by = 'code_year'
    if instance is None and name_ar and year_obj:
        instance = qs.filter(name_ar__iexact=name_ar, academic_year=year_obj).first()
        if instance:
            matched_by = 'name_year'

    fields = {
        'name_ar': name_ar or code or 'مركز امتحاني',
        'code': code or str(control_id or ''),
        'organization': org,
        'academic_year': year_obj,
        'governorate': gov,
        'directorate': dir_obj,
        'manager_name': _clean_optional_str(payload.get('manager_name'), max_len=150) or '',
        'students_capacity': _parse_optional_int(payload.get('students_capacity')),
        'reserve_capacity': _parse_optional_int(payload.get('reserve_capacity')),
        'committees_num': _parse_optional_int(payload.get('committees_num')),
        'teacher_committee_capacity': _parse_optional_int(payload.get('teacher_committee_capacity')),
        'is_active': _parse_bool(payload.get('is_active'), default=True),
        'is_backup': _parse_bool(payload.get('is_backup'), default=False),
        'use_reserve_capacity': _parse_bool(payload.get('use_reserve_capacity'), default=False),
        'control_id': control_id,
    }
    with transaction.atomic():
        if instance is None:
            instance = ExamCenter(**fields)
            instance.save()
            return instance, True, matched_by

        changed = False
        for attr, val in fields.items():
            if val is not None and getattr(instance, attr) != val:
                setattr(instance, attr, val)
                changed = True
        if changed:
            instance.save()
        return instance, False, matched_by


def upsert_exam_committee(payload: dict):
    control_id = _parse_optional_int(payload.get('control_id'))
    name = _clean_optional_str(payload.get('name') or payload.get('name_ar'), max_len=100)
    year_obj = resolve_academic_year(
        academic_year=payload.get('academic_year'),
        year_control_id=payload.get('year_control_id'),
        hijri_year=normalize_year_str(payload.get('hijri_year')),
    )
    center = None
    c_cid = _parse_optional_int(payload.get('exam_center_control_id'))
    if c_cid is not None:
        center = ExamCenter.objects.filter(control_id=c_cid, is_deleted=False).first()
    if center is None and payload.get('exam_center_code'):
        qs_c = ExamCenter.objects.filter(code__iexact=str(payload.get('exam_center_code')).strip(), is_deleted=False)
        if year_obj:
            qs_c = qs_c.filter(academic_year=year_obj)
        center = qs_c.first()
    if center is None and payload.get('exam_center'):
        cid = _parse_optional_int(payload.get('exam_center'))
        if cid:
            center = ExamCenter.objects.filter(id=cid, is_deleted=False).first()
    if center is None:
        raise ValueError("تعذر مطابقة المركز الامتحاني للجنة")

    qs = ExamCommittee.objects.filter(is_deleted=False)
    instance = None
    matched_by = None
    if control_id is not None:
        instance = qs.filter(control_id=control_id).first()
        if instance:
            matched_by = 'control_id'
    if instance is None and name:
        instance = qs.filter(exam_center=center, name__iexact=name).first()
        if instance:
            matched_by = 'center_name'

    num_students = _parse_optional_int(payload.get('num_students')) or 0
    with transaction.atomic():
        if instance is None:
            instance = ExamCommittee.objects.create(
                name=name or f"لجنة {control_id}",
                num_students=num_students,
                exam_center=center,
                academic_year=year_obj or center.academic_year,
                control_id=control_id,
            )
            return instance, True, matched_by

        changed = False
        for attr, val in (('control_id', control_id), ('name', name), ('num_students', num_students), ('exam_center', center), ('academic_year', year_obj or center.academic_year)):
            if val is not None and getattr(instance, attr) != val:
                setattr(instance, attr, val)
                changed = True
        if changed:
            instance.save()
        return instance, False, matched_by


def upsert_school_center_distribution(payload: dict):
    control_id = _parse_optional_int(payload.get('control_id'))
    year_obj = resolve_academic_year(
        academic_year=payload.get('academic_year'),
        year_control_id=payload.get('year_control_id'),
        hijri_year=normalize_year_str(payload.get('hijri_year')),
    )
    org, _ = resolve_organization(
        ex_id=payload.get('organization_ex_id'),
        branch_no=payload.get('organization_branch_no'),
        org_id=payload.get('organization'),
    )
    center = None
    c_cid = _parse_optional_int(payload.get('exam_center_control_id'))
    if c_cid is not None:
        center = ExamCenter.objects.filter(control_id=c_cid, is_deleted=False).first()
    if center is None and payload.get('exam_center_code'):
        qs_c = ExamCenter.objects.filter(code__iexact=str(payload.get('exam_center_code')).strip(), is_deleted=False)
        if year_obj:
            qs_c = qs_c.filter(academic_year=year_obj)
        center = qs_c.first()
    if org is None or center is None or year_obj is None:
        raise ValueError("تعذر مطابقة المدرسة أو المركز أو السنة لتوزيع المراكز")

    qs = SchoolCenterDistribution.objects.filter(is_deleted=False)
    instance = None
    matched_by = None
    if control_id is not None:
        instance = qs.filter(control_id=control_id).first()
        if instance:
            matched_by = 'control_id'
    if instance is None:
        instance = qs.filter(organization=org, exam_center=center, academic_year=year_obj).first()
        if instance:
            matched_by = 'org_center_year'

    students_count = _parse_optional_int(payload.get('students_count')) or 0
    with transaction.atomic():
        if instance is None:
            instance = SchoolCenterDistribution.objects.create(
                academic_year=year_obj,
                exam_center=center,
                organization=org,
                students_count=students_count,
                control_id=control_id,
            )
            return instance, True, matched_by

        changed = False
        for attr, val in (('control_id', control_id), ('students_count', students_count), ('exam_center', center), ('organization', org), ('academic_year', year_obj)):
            if val is not None and getattr(instance, attr) != val:
                setattr(instance, attr, val)
                changed = True
        if changed:
            instance.save()
        return instance, False, matched_by


def upsert_student(payload: dict):
    ex_id = _parse_optional_uuid(payload.get('ex_id'))
    control_id = _parse_optional_int(payload.get('control_id'))
    academic_number = _parse_optional_int(payload.get('academic_number'))
    student_id = _clean_optional_str(payload.get('student_id'), max_len=50)
    name_ar = _clean_optional_str(payload.get('name_ar'), max_len=150)
    name_en = _clean_optional_str(payload.get('name_en'), max_len=150)
    birthdate = _parse_optional_date(payload.get('birthdate') or payload.get('birth_date'))

    country, _ = _resolve_country(ex_id=payload.get('country_ex_id'), code=payload.get('country_code'))
    nationality, _ = _resolve_country(ex_id=payload.get('nationality_ex_id'), code=payload.get('nationality_code'))
    dir_obj, _ = _resolve_directorate(ex_id=payload.get('directorate_ex_id'), code=payload.get('directorate_code'))
    gov_obj, _ = _resolve_governorate(ex_id=payload.get('governorate_ex_id'), code=payload.get('governorate_code'))
    if gov_obj is None and dir_obj is not None:
        gov_obj = getattr(dir_obj, 'fk_governorate', None)
    org, _ = resolve_organization(
        ex_id=payload.get('organization_ex_id'),
        branch_no=payload.get('organization_branch_no'),
        org_id=payload.get('organization'),
    )
    reg_year = resolve_academic_year(
        academic_year=payload.get('registration_date'),
        year_control_id=payload.get('registration_year_control_id'),
        hijri_year=normalize_year_str(payload.get('registration_year_hijri')),
    )

    qs = Student.objects.filter(is_deleted=False)
    instance = None
    matched_by = None
    if ex_id is not None:
        instance = qs.filter(ex_id=ex_id).first()
        if instance:
            matched_by = 'ex_id'
    if instance is None and control_id is not None:
        instance = qs.filter(control_id=control_id).first()
        if instance:
            matched_by = 'control_id'
    if instance is None and academic_number is not None:
        instance = qs.filter(academic_number=academic_number).first()
        if instance:
            matched_by = 'academic_number'
    if instance is None and student_id:
        cand = qs.filter(student_id__iexact=student_id)
        if ex_id is not None:
            cand = cand.filter(Q(ex_id__isnull=True) | Q(ex_id=ex_id))
        if control_id is not None:
            cand = cand.filter(Q(control_id__isnull=True) | Q(control_id=control_id))
        instance = cand.first()
        if instance:
            matched_by = 'student_id'
    if instance is None and name_ar and birthdate and dir_obj:
        cand = qs.filter(name_ar__iexact=name_ar, birthdate=birthdate, directorate=dir_obj)
        if ex_id is not None:
            cand = cand.filter(Q(ex_id__isnull=True) | Q(ex_id=ex_id))
        if control_id is not None:
            cand = cand.filter(Q(control_id__isnull=True) | Q(control_id=control_id))
        instance = cand.first()
        if instance:
            matched_by = 'name_birth_dir'

    gender_val = _parse_optional_int(payload.get('gender'))
    if gender_val not in (1, 2):
        gender_val = 1

    fields = {
        'ex_id': ex_id,
        'control_id': control_id,
        'academic_number': academic_number,
        'student_id': student_id,
        'name_ar': name_ar,
        'name_en': name_en,
        'gender': gender_val,
        'birthdate': birthdate,
        'birth_place': _clean_optional_str(payload.get('birth_place'), max_len=100),
        'address': _clean_optional_str(payload.get('address'), max_len=255),
        'phone_number': _clean_optional_str(payload.get('phone_number'), max_len=20),
        'home_number': _clean_optional_str(payload.get('home_number'), max_len=20),
        'parent_name': _clean_optional_str(payload.get('parent_name') or payload.get('guardian_name'), max_len=150),
        'parent_relation': _clean_optional_str(payload.get('parent_relation'), max_len=100),
        'country': country,
        'nationality': nationality,
        'directorate': dir_obj,
        'governorate': gov_obj,
        'organization': org,
        'registration_date': reg_year,
        'is_active': _parse_bool(payload.get('is_active'), default=True),
    }

    with transaction.atomic():
        if instance is None:
            if not name_ar:
                raise ValueError("name_ar مطلوب لإنشاء الطالب")
            create_data = {k: v for k, v in fields.items() if v is not None}
            instance = Student(**create_data)
            instance.save()
            created = True
        else:
            changed = False
            for attr, val in fields.items():
                if val is not None and val != '' and getattr(instance, attr) != val:
                    setattr(instance, attr, val)
                    changed = True
            if changed:
                instance.save()
            created = False

        sync_student_metadata(instance, payload)
        return instance, created, matched_by


def upsert_student_enrollment(payload: dict):
    control_id = _parse_optional_int(payload.get('control_id'))
    student_obj = None
    st_ex = _parse_optional_uuid(payload.get('student_ex_id'))
    if st_ex:
        student_obj = Student.objects.filter(ex_id=st_ex, is_deleted=False).first()
    if student_obj is None and payload.get('student_control_id'):
        student_obj = Student.objects.filter(control_id=_parse_optional_int(payload.get('student_control_id')), is_deleted=False).first()
    if student_obj is None and payload.get('student_academic_number'):
        student_obj = Student.objects.filter(academic_number=_parse_optional_int(payload.get('student_academic_number')), is_deleted=False).first()

    org, _ = resolve_organization(
        ex_id=payload.get('organization_ex_id'),
        branch_no=payload.get('organization_branch_no'),
        org_id=payload.get('organization'),
    )
    ct, _ = resolve_school_class_track(
        control_id=payload.get('class_track_control_id'),
        level_control_id=payload.get('level_control_id'),
        level_code=payload.get('level_code'),
        track_control_id=payload.get('track_control_id'),
        track_code=payload.get('track_code'),
    )
    year_obj = resolve_academic_year(
        academic_year=payload.get('academic_year'),
        year_control_id=payload.get('year_control_id'),
        hijri_year=normalize_year_str(payload.get('hijri_year')),
    )
    section_obj = None
    if payload.get('section_control_id'):
        section_obj = SchoolSection.objects.filter(control_id=_parse_optional_int(payload.get('section_control_id')), is_deleted=False).first()

    if student_obj is None or org is None or ct is None or year_obj is None:
        raise ValueError("تعذر مطابقة الطالب أو المدرسة أو مسار الصف أو السنة لقيد الطالب")

    qs = StudentEnrollment.objects.filter(is_deleted=False)
    instance = None
    matched_by = None
    if control_id is not None:
        instance = qs.filter(control_id=control_id).first()
        if instance:
            matched_by = 'control_id'
    if instance is None:
        instance = qs.filter(student=student_obj, academic_year=year_obj).first()
        if instance:
            matched_by = 'student_year'

    fields = {
        'student': student_obj,
        'organization': org,
        'class_track': ct,
        'section': section_obj,
        'academic_year': year_obj,
        'status': _parse_bool(payload.get('status'), default=True),
        'study_mode': _parse_optional_int(payload.get('study_mode')) or 1,
        'eligibility_status': _parse_optional_int(payload.get('eligibility_status')) or 1,
        'progress_status': _parse_optional_int(payload.get('progress_status')) or 1,
        'withdrawal_date': _parse_optional_date(payload.get('withdrawal_date')),
        'withdrawal_reason': payload.get('withdrawal_reason'),
        'control_id': control_id,
    }
    with transaction.atomic():
        if instance is None:
            instance = StudentEnrollment(**fields)
            instance.save()
            return instance, True, matched_by

        changed = False
        for attr, val in fields.items():
            if val is not None and getattr(instance, attr) != val:
                setattr(instance, attr, val)
                changed = True
        if changed:
            instance.save()
        return instance, False, matched_by


def upsert_student_seat_assignment(payload: dict):
    control_id = _parse_optional_int(payload.get('control_id'))
    is_retake = _parse_bool(payload.get('is_retake'), default=False)
    source_model = payload.get('control_source_model') or (
        StudentSeatAssignment.SourceModel.RETAKE_SEAT
        if is_retake
        else StudentSeatAssignment.SourceModel.SEAT
    )
    if source_model == StudentSeatAssignment.SourceModel.RETAKE_SEAT:
        is_retake = True

    enr = None
    if payload.get('enrollment_control_id'):
        enr = StudentEnrollment.objects.filter(control_id=_parse_optional_int(payload.get('enrollment_control_id')), is_deleted=False).first()
    if enr is None and payload.get('enrollment'):
        enr = StudentEnrollment.objects.filter(id=_parse_optional_int(payload.get('enrollment')), is_deleted=False).first()
    if enr is None:
        raise ValueError("تعذر مطابقة قيد الطالب (enrollment) لرقم الجلوس")

    year_obj = resolve_academic_year(
        academic_year=payload.get('academic_year'),
        year_control_id=payload.get('year_control_id'),
        hijri_year=normalize_year_str(payload.get('hijri_year')),
    ) or enr.academic_year

    center = None
    if payload.get('exam_center_control_id'):
        center = ExamCenter.objects.filter(control_id=_parse_optional_int(payload.get('exam_center_control_id')), is_deleted=False).first()
    committee = None
    if payload.get('committee_control_id'):
        committee = ExamCommittee.objects.filter(control_id=_parse_optional_int(payload.get('committee_control_id')), is_deleted=False).first()

    exam_round = _parse_optional_int(payload.get('exam_round')) or (2 if is_retake else 1)

    qs = StudentSeatAssignment.objects.filter(is_deleted=False)
    instance = None
    matched_by = None
    if control_id is not None:
        instance = qs.filter(control_source_model=source_model, control_id=control_id).first()
        if instance:
            matched_by = 'control_id'
    if instance is None:
        instance = qs.filter(enrollment=enr, exam_round=exam_round, is_retake=is_retake).first()
        if instance:
            matched_by = 'enrollment_round'

    fields = {
        'enrollment': enr,
        'student': enr.student,
        'academic_year': year_obj,
        'exam_center': center,
        'committee': committee,
        'exam_round': exam_round,
        'is_retake': is_retake,
        'seat_number': _clean_optional_str(payload.get('seat_number') or payload.get('seatnumber'), max_len=20),
        'secret_number': _clean_optional_str(payload.get('secret_number') or payload.get('secretnumber'), max_len=30),
        'psn': _clean_optional_str(payload.get('psn'), max_len=30),
        'issue_date': _parse_optional_date(payload.get('issue_date')),
        'previous_seat_number': _clean_optional_str(payload.get('previous_seat_number'), max_len=30),
        'is_approved': _parse_bool(payload.get('is_approved'), default=True),
        'is_withheld': _parse_bool(payload.get('is_withheld'), default=False),
        'withhold_reason': _clean_optional_str(payload.get('withhold_reason'), max_len=500),
        'control_source_model': source_model,
        'control_id': control_id,
    }
    with transaction.atomic():
        if instance is None:
            instance = StudentSeatAssignment(**fields)
            instance.save()
            return instance, True, matched_by

        changed = False
        for attr, val in fields.items():
            if val is not None and getattr(instance, attr) != val:
                setattr(instance, attr, val)
                changed = True
        if changed:
            instance.save()
        return instance, False, matched_by
