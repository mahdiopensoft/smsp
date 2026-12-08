from django.db import transaction
from academic.choices.common_choices import IdentifyTypeChoice
from academic.models.common.Guardian import Guardian
from academic.models.common.Religion import Religion
from academic.models.common.StudentClassification import StudentClassification
from academic.utils.school_level_sync import (
    _clean_optional_str,
    _parse_bool,
    _parse_optional_int,
    normalize_level_name,
)


def normalize_identity_type(raw):
    """Normalize guardian identity_type from integer code or Arabic/English string."""
    if raw is None or raw == '' or isinstance(raw, bool):
        return None
    val = _parse_optional_int(raw)
    if val in IdentifyTypeChoice.values:
        return val
    text = str(raw).strip().lower()
    mapping = {
        'شخصية': IdentifyTypeChoice.ID_CARD,
        'بطاقة شخصية': IdentifyTypeChoice.ID_CARD,
        'id_card': IdentifyTypeChoice.ID_CARD,
        'جواز': IdentifyTypeChoice.PASSPORT,
        'جواز سفر': IdentifyTypeChoice.PASSPORT,
        'passport': IdentifyTypeChoice.PASSPORT,
        'شهادة ميلاد': IdentifyTypeChoice.BIRTH_CERTIFICATE,
        'ميلاد': IdentifyTypeChoice.BIRTH_CERTIFICATE,
        'birth_certificate': IdentifyTypeChoice.BIRTH_CERTIFICATE,
    }
    return mapping.get(text)


def resolve_religion(control_id=None, ex_id=None, code=None, name_ar=None, include_inactive=True):
    """
    Resolve active Religion using priority:
    1) control_id
    2) ex_id
    3) code
    4) name_ar (exact then normalized)
    """
    qs = Religion.objects.filter(is_deleted=False)
    if not include_inactive:
        qs = qs.filter(is_active=True)

    cid = _parse_optional_int(control_id)
    if cid is not None:
        match = qs.filter(control_id=cid).first()
        if match is not None:
            return match, 'control_id'

    clean_ex = _clean_optional_str(ex_id, max_len=100)
    if clean_ex:
        match = qs.filter(ex_id__iexact=clean_ex).first()
        if match is not None:
            return match, 'ex_id'

    clean_code = _clean_optional_str(code, max_len=50)
    if clean_code:
        match = qs.filter(code__iexact=clean_code).first()
        if match is not None:
            return match, 'code'

    clean_name = _clean_optional_str(name_ar, max_len=100)
    if clean_name:
        match = qs.filter(name_ar__iexact=clean_name).first()
        if match is not None:
            return match, 'name_ar'
        norm_target = normalize_level_name(clean_name)
        if norm_target:
            for cand in qs.only('id', 'name_ar'):
                if normalize_level_name(cand.name_ar) == norm_target:
                    return cand, 'name_ar'

    return None, None


def upsert_religion(payload: dict):
    """Idempotent upsert for Religion (control.system_management.Religion)."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    control_id = _parse_optional_int(payload.get('control_id'))
    ex_id = _clean_optional_str(payload.get('ex_id'), max_len=100)
    code = _clean_optional_str(payload.get('code'), max_len=50)
    name_ar = _clean_optional_str(payload.get('name_ar') or payload.get('name'), max_len=100)
    name_en = _clean_optional_str(payload.get('name_en'), max_len=100)
    is_active = _parse_bool(payload.get('is_active') if 'is_active' in payload else payload.get('active'), default=True)

    instance, matched_by = resolve_religion(
        control_id=control_id,
        ex_id=ex_id,
        code=code,
        name_ar=name_ar,
        include_inactive=True,
    )

    with transaction.atomic():
        if instance is None:
            if not name_ar:
                raise ValueError("name_ar مطلوب لإنشاء الديانة")
            instance = Religion(
                ex_id=ex_id,
                code=code,
                name_ar=name_ar,
                name_en=name_en,
                is_active=is_active,
                control_id=control_id,
            )
            instance.full_clean()
            instance.save()
            return instance, True, matched_by

        changed = False
        for attr, val in (
            ('control_id', control_id),
            ('ex_id', ex_id),
            ('code', code),
            ('name_ar', name_ar),
            ('name_en', name_en),
        ):
            if val is not None and val != '' and getattr(instance, attr) != val:
                setattr(instance, attr, val)
                changed = True
        if ('is_active' in payload or 'active' in payload) and instance.is_active != is_active:
            instance.is_active = is_active
            changed = True

        if changed:
            instance.full_clean()
            instance.save()
        return instance, False, matched_by


def resolve_student_classification(control_id=None, name=None, include_inactive=True):
    """Resolve active StudentClassification by control_id then name."""
    qs = StudentClassification.objects.filter(is_deleted=False)
    if not include_inactive:
        qs = qs.filter(is_active=True)

    cid = _parse_optional_int(control_id)
    if cid is not None:
        match = qs.filter(control_id=cid).first()
        if match is not None:
            return match, 'control_id'

    clean_name = _clean_optional_str(name, max_len=150)
    if clean_name:
        match = qs.filter(name__iexact=clean_name).first()
        if match is not None:
            return match, 'name'
        norm_target = normalize_level_name(clean_name)
        if norm_target:
            for cand in qs.only('id', 'name'):
                if normalize_level_name(cand.name) == norm_target:
                    return cand, 'name'

    return None, None


def upsert_student_classification(payload: dict):
    """Idempotent upsert for StudentClassification."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    control_id = _parse_optional_int(payload.get('control_id'))
    name = _clean_optional_str(payload.get('name') or payload.get('name_ar'), max_len=150)
    description = payload.get('description')
    color = _clean_optional_str(payload.get('color'), max_len=20) or '#1976D2'
    is_active = _parse_bool(payload.get('is_active') if 'is_active' in payload else payload.get('active'), default=True)

    instance, matched_by = resolve_student_classification(
        control_id=control_id,
        name=name,
        include_inactive=True,
    )

    with transaction.atomic():
        if instance is None:
            if not name:
                raise ValueError("name مطلوب لإنشاء تصنيف الطالب")
            instance = StudentClassification(
                name=name,
                description=description,
                color=color,
                is_active=is_active,
                control_id=control_id,
            )
            instance.full_clean()
            instance.save()
            return instance, True, matched_by

        changed = False
        if control_id is not None and instance.control_id != control_id:
            instance.control_id = control_id
            changed = True
        if name and instance.name != name:
            instance.name = name
            changed = True
        if 'description' in payload and instance.description != description:
            instance.description = description
            changed = True
        if payload.get('color') and instance.color != color:
            instance.color = color
            changed = True
        if ('is_active' in payload or 'active' in payload) and instance.is_active != is_active:
            instance.is_active = is_active
            changed = True

        if changed:
            instance.full_clean()
            instance.save()
        return instance, False, matched_by


def resolve_guardian(control_id=None, ex_id=None, identity_number=None, phone_number=None, name=None):
    """
    Resolve active Guardian using priority:
    1) control_id
    2) ex_id
    3) identity_number
    4) phone_number
    5) exact name (fallback only when unique)
    """
    qs = Guardian.objects.filter(is_deleted=False)

    cid = _parse_optional_int(control_id)
    if cid is not None:
        match = qs.filter(control_id=cid).first()
        if match is not None:
            return match, 'control_id'

    clean_ex = _clean_optional_str(ex_id, max_len=100)
    if clean_ex:
        match = qs.filter(ex_id__iexact=clean_ex).first()
        if match is not None:
            return match, 'ex_id'

    clean_id_num = _clean_optional_str(identity_number, max_len=100)
    if clean_id_num:
        match = qs.filter(identity_number__iexact=clean_id_num).first()
        if match is not None:
            return match, 'identity_number'

    clean_phone = _clean_optional_str(phone_number, max_len=30)
    if clean_phone:
        match = qs.filter(phone_number__iexact=clean_phone).first()
        if match is not None:
            return match, 'phone_number'

    clean_name = _clean_optional_str(name, max_len=150)
    if clean_name:
        matches = qs.filter(name__iexact=clean_name)
        if matches.count() == 1:
            return matches.first(), 'name'

    return None, None


def upsert_guardian(payload: dict):
    """Idempotent upsert for Guardian."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    control_id = _parse_optional_int(payload.get('control_id'))
    ex_id = _clean_optional_str(payload.get('ex_id'), max_len=100)
    name = _clean_optional_str(payload.get('name') or payload.get('parent_name'), max_len=150)
    identity_type = normalize_identity_type(payload.get('identity_type'))
    identity_number = _clean_optional_str(payload.get('identity_number'), max_len=100)
    phone_number = _clean_optional_str(payload.get('phone_number'), max_len=30)
    home_number = _clean_optional_str(payload.get('home_number'), max_len=30)
    job = _clean_optional_str(payload.get('job'), max_len=150)
    address = _clean_optional_str(payload.get('address'), max_len=255)

    instance, matched_by = resolve_guardian(
        control_id=control_id,
        ex_id=ex_id,
        identity_number=identity_number,
        phone_number=phone_number,
        name=name,
    )

    with transaction.atomic():
        if instance is None:
            if not name:
                raise ValueError("name مطلوب لإنشاء ولي الأمر")
            instance = Guardian(
                ex_id=ex_id,
                name=name,
                identity_type=identity_type,
                identity_number=identity_number,
                phone_number=phone_number,
                home_number=home_number,
                job=job,
                address=address,
                control_id=control_id,
            )
            instance.full_clean()
            instance.save()
            return instance, True, matched_by

        changed = False
        for attr, val in (
            ('control_id', control_id),
            ('ex_id', ex_id),
            ('name', name),
            ('identity_type', identity_type),
            ('identity_number', identity_number),
            ('phone_number', phone_number),
            ('home_number', home_number),
            ('job', job),
            ('address', address),
        ):
            if val is not None and val != '' and getattr(instance, attr) != val:
                setattr(instance, attr, val)
                changed = True

        if changed:
            instance.full_clean()
            instance.save()
        return instance, False, matched_by


def sync_student_metadata(student, payload: dict):
    """
    Sync Student religion_fk, guardian, and classifications M2M from mixed Control/SMSP payloads.
    Preserves flat compatibility fields (religion, parent_name, home_number).
    """
    updated_fields = []

    rel_obj = None
    if payload.get('religion_fk'):
        rel_id = _parse_optional_int(payload.get('religion_fk'))
        if rel_id:
            rel_obj = Religion.objects.filter(id=rel_id, is_deleted=False).first()
    if rel_obj is None and (
        payload.get('fk_religion')
        or payload.get('religion_control_id')
        or payload.get('religion_code')
        or payload.get('religion')
    ):
        rel_payload = payload.get('fk_religion') if isinstance(payload.get('fk_religion'), dict) else {}
        rel_obj, _ = resolve_religion(
            control_id=rel_payload.get('control_id') or payload.get('religion_control_id') or (
                payload.get('fk_religion') if not isinstance(payload.get('fk_religion'), dict) else None
            ),
            ex_id=rel_payload.get('ex_id'),
            code=rel_payload.get('code') or payload.get('religion_code'),
            name_ar=rel_payload.get('name_ar') or payload.get('religion'),
        )
        if rel_obj is None and payload.get('fk_religion') and not isinstance(payload.get('fk_religion'), dict):
            fk_rel_id = _parse_optional_int(payload.get('fk_religion'))
            if fk_rel_id:
                rel_obj = Religion.objects.filter(id=fk_rel_id, is_deleted=False).first()
        if rel_obj is None and _clean_optional_str(payload.get('religion'), max_len=100):
            rel_obj, _, _ = upsert_religion({
                'name_ar': payload.get('religion'),
                'code': payload.get('religion_code'),
            })

    if rel_obj is not None:
        if student.religion_fk_id != rel_obj.id:
            student.religion_fk = rel_obj
            updated_fields.append('religion_fk')
        if student.religion != rel_obj.name_ar[:50]:
            student.religion = rel_obj.name_ar[:50]
            updated_fields.append('religion')

    guard_obj = None
    if payload.get('guardian'):
        gid = _parse_optional_int(payload.get('guardian'))
        if gid:
            guard_obj = Guardian.objects.filter(id=gid, is_deleted=False).first()
    if guard_obj is None and (
        payload.get('fk_guardian')
        or payload.get('guardian_control_id')
        or payload.get('guardian_identity_number')
    ):
        g_payload = payload.get('fk_guardian') if isinstance(payload.get('fk_guardian'), dict) else {
            'control_id': payload.get('guardian_control_id') or payload.get('fk_guardian'),
            'name': payload.get('parent_name') or payload.get('guardian_name'),
            'identity_type': payload.get('guardian_identity_type'),
            'identity_number': payload.get('guardian_identity_number'),
            'phone_number': payload.get('guardian_phone') or payload.get('phone_number'),
            'home_number': payload.get('home_number'),
            'job': payload.get('guardian_job'),
            'address': payload.get('guardian_address'),
        }
        guard_obj, _ = resolve_guardian(
            control_id=g_payload.get('control_id'),
            ex_id=g_payload.get('ex_id'),
            identity_number=g_payload.get('identity_number'),
            phone_number=g_payload.get('phone_number'),
            name=g_payload.get('name'),
        )
        if guard_obj is None and payload.get('fk_guardian') and not isinstance(payload.get('fk_guardian'), dict):
            fk_g_id = _parse_optional_int(payload.get('fk_guardian'))
            if fk_g_id:
                guard_obj = Guardian.objects.filter(id=fk_g_id, is_deleted=False).first()
        if guard_obj is None and _clean_optional_str(g_payload.get('name'), max_len=150):
            guard_obj, _, _ = upsert_guardian(g_payload)

    if guard_obj is not None:
        if student.guardian_id != guard_obj.id:
            student.guardian = guard_obj
            updated_fields.append('guardian')
        if not student.parent_name:
            student.parent_name = guard_obj.name[:150]
            updated_fields.append('parent_name')

    if updated_fields:
        student.save(update_fields=list(dict.fromkeys(updated_fields)))

    # Sync M2M classifications if passed
    raw_cls = payload.get('classifications')
    if isinstance(raw_cls, list):
        resolved_ids = []
        for item in raw_cls:
            if isinstance(item, dict):
                cls_obj, _, _ = upsert_student_classification(item)
                resolved_ids.append(cls_obj.id)
            else:
                cls_id = _parse_optional_int(item)
                if cls_id is not None:
                    cls_obj = StudentClassification.objects.filter(id=cls_id, is_deleted=False).first()
                    if cls_obj is None:
                        cls_obj, _ = resolve_student_classification(control_id=cls_id)
                    if cls_obj is not None:
                        resolved_ids.append(cls_obj.id)
                elif isinstance(item, str) and item.strip():
                    cls_obj, _, _ = upsert_student_classification({'name': item.strip()})
                    resolved_ids.append(cls_obj.id)
        student.classifications.set(resolved_ids)
