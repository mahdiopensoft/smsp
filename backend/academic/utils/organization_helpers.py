import uuid
from django.db.models import Q
from OpenSoftCoreV41.common.models.Branch import Organization as CoreOrg

SYSTEM_BY_INSTITUTION_TYPE = {
    'school': 'access-login-role-school',
    'university': 'access-login-role-university-management-system',
    'institute': 'access-login-role-institute',
}

INSTITUTION_TYPE_BY_SYSTEM = {
    'access-login-role-school': 'school',
    'access-login-role-university-management-system': 'university',
    'access-login-role-institute': 'institute',
}

EXCLUDED_NON_SCHOOL_SYSTEMS = [
    'access-login-role-university-management-system',
    'access-login-role-institute',
    'access-login-role-control',
    'access-login-role-portal',
    'access-login-role-enterprise-resource-planning',
]


def infer_institution_type(org=None, sys_type=None, company_level=None):
    """Map Core Organization metadata (`type_of_main_system`, `company_level`) to Question Bank institution_type."""
    if org is not None:
        sys_type = getattr(org, 'type_of_main_system', sys_type)
        company_level = getattr(org, 'company_level', company_level)

    if sys_type in INSTITUTION_TYPE_BY_SYSTEM:
        return INSTITUTION_TYPE_BY_SYSTEM[sys_type]
    if company_level == 20:
        return 'ministry'
    if company_level == 30:
        return 'governorate'
    if company_level == 40:
        return 'directorate'
    return 'school'


def filter_core_orgs_by_institution_type(qs, inst_type):
    """Filter a Core Organization queryset by Question Bank `institution_type`."""
    if not inst_type or inst_type == 'all':
        return qs
    if inst_type == 'university':
        return qs.filter(type_of_main_system='access-login-role-university-management-system')
    if inst_type == 'institute':
        return qs.filter(type_of_main_system='access-login-role-institute')
    if inst_type == 'school':
        return qs.filter(company_level__in=[50, 60]).exclude(
            type_of_main_system__in=EXCLUDED_NON_SCHOOL_SYSTEMS
        )
    if inst_type == 'ministry':
        return qs.filter(company_level=20)
    if inst_type == 'governorate':
        return qs.filter(company_level=30)
    if inst_type == 'directorate':
        return qs.filter(company_level=40)
    return qs


def filter_students_by_institution_type(qs, inst_type, student_prefix='', org_prefix='organization__'):
    """Filter Student (or related Registration via prefix) queryset by `institution_type`."""
    if not inst_type or inst_type == 'all':
        return qs
    if inst_type == 'university':
        return qs.filter(
            Q(**{f'{org_prefix}type_of_main_system': 'access-login-role-university-management-system'}) |
            Q(**{f'{student_prefix}university_college__isnull': False}) |
            Q(**{f'{student_prefix}university_specialization__isnull': False})
        )
    if inst_type == 'institute':
        return qs.filter(
            Q(**{f'{org_prefix}type_of_main_system': 'access-login-role-institute'}) |
            Q(**{f'{student_prefix}institute_field__isnull': False}) |
            Q(**{f'{student_prefix}institute_specialization__isnull': False})
        )
    if inst_type == 'school':
        return qs.exclude(
            **{f'{org_prefix}type_of_main_system__in': [
                'access-login-role-university-management-system',
                'access-login-role-institute',
            ]}
        ).exclude(
            Q(**{f'{student_prefix}university_college__isnull': False}) |
            Q(**{f'{student_prefix}university_specialization__isnull': False}) |
            Q(**{f'{student_prefix}university_department__isnull': False}) |
            Q(**{f'{student_prefix}university_level__isnull': False}) |
            Q(**{f'{student_prefix}institute_field__isnull': False}) |
            Q(**{f'{student_prefix}institute_specialization__isnull': False}) |
            Q(**{f'{student_prefix}institute_education_system__isnull': False}) |
            Q(**{f'{student_prefix}institute_level__isnull': False})
        ).filter(
            Q(**{f'{student_prefix}class_track__isnull': False}) |
            Q(**{f'{org_prefix}company_level': 50}) |
            Q(**{f'{org_prefix}type_of_main_system__in': [
                'access-login-role-school',
                'access-login-role-unified-educational-platform',
            ]}) |
            Q(**{f'{student_prefix}organization__isnull': True})
        )
    return qs


def resolve_gov_and_dir_ids(gov_ids=None, dir_ids=None):
    """
    Resolve raw governorate/directorate IDs (which may be either CoreOrg IDs or geographic IDs)
    into sets of `(gov_org_ids, gov_geo_ids, dir_org_ids, dir_geo_ids)`.
    """
    gov_input = {int(x) for x in (gov_ids or []) if str(x).isdigit()}
    dir_input = {int(x) for x in (dir_ids or []) if str(x).isdigit()}

    gov_org_ids = set(gov_input)
    gov_geo_ids = set(gov_input)
    if gov_input:
        for co in CoreOrg.objects.filter(
            Q(id__in=gov_input) | Q(fk_governorate_id__in=gov_input),
            company_level=30,
            is_deleted=False,
        ).values('id', 'fk_governorate_id'):
            gov_org_ids.add(co['id'])
            if co['fk_governorate_id']:
                gov_geo_ids.add(co['fk_governorate_id'])

    dir_org_ids = set(dir_input)
    dir_geo_ids = set(dir_input)
    if dir_input:
        for co in CoreOrg.objects.filter(
            Q(id__in=dir_input) | Q(fk_directorate_id__in=dir_input),
            company_level=40,
            is_deleted=False,
        ).values('id', 'fk_directorate_id'):
            dir_org_ids.add(co['id'])
            if co['fk_directorate_id']:
                dir_geo_ids.add(co['fk_directorate_id'])

    return {
        'gov_org_ids': list(gov_org_ids),
        'gov_geo_ids': list(gov_geo_ids),
        'dir_org_ids': list(dir_org_ids),
        'dir_geo_ids': list(dir_geo_ids),
    }


def resolve_core_org_geo_ids(org):
    """Return `(governorate_id, directorate_id)` for a CoreOrg instance, walking parents if omitted."""
    if not org:
        return None, None
    dir_id = getattr(org, 'fk_directorate_id', None)
    gov_id = getattr(org, 'fk_governorate_id', None)
    parent = getattr(org, 'fk_parent_organization', None)
    visited = {getattr(org, 'pk', None)}
    while parent is not None and (not dir_id or not gov_id):
        pid = getattr(parent, 'pk', None)
        if pid in visited:
            break
        visited.add(pid)
        if not dir_id:
            dir_id = getattr(parent, 'fk_directorate_id', None)
        if not gov_id:
            gov_id = getattr(parent, 'fk_governorate_id', None)
        parent = getattr(parent, 'fk_parent_organization', None)
    return gov_id, dir_id


def filter_core_orgs_by_geo(qs, gov_ids=None, dir_ids=None, field_prefix=''):
    """Filter a CoreOrg queryset (directly or via relation prefix) by governorate and/or directorate IDs."""
    resolved = resolve_gov_and_dir_ids(gov_ids=gov_ids, dir_ids=dir_ids)
    g_orgs, g_geos = resolved['gov_org_ids'], resolved['gov_geo_ids']
    d_orgs, d_geos = resolved['dir_org_ids'], resolved['dir_geo_ids']

    if g_orgs or g_geos:
        qs = qs.filter(
            Q(**{f'{field_prefix}fk_governorate_id__in': g_geos}) |
            Q(**{f'{field_prefix}fk_parent_organization_id__in': g_orgs}) |
            Q(**{f'{field_prefix}fk_parent_organization__fk_governorate_id__in': g_geos}) |
            Q(**{f'{field_prefix}fk_parent_organization__fk_parent_organization_id__in': g_orgs}) |
            Q(**{f'{field_prefix}id__in': g_orgs})
        )

    if d_orgs or d_geos:
        qs = qs.filter(
            Q(**{f'{field_prefix}fk_directorate_id__in': d_geos}) |
            Q(**{f'{field_prefix}fk_parent_organization_id__in': d_orgs}) |
            Q(**{f'{field_prefix}id__in': d_orgs})
        )

    return qs


def generate_core_org_identifiers(org_model=CoreOrg, inst_type='school'):
    """Generate safe <=10 char `(branch_no, url)` strings matching Core Organization DB column lengths."""
    numeric_nos = [
        int(str(b).strip())
        for b in org_model.objects.values_list('branch_no', flat=True)
        if str(b or '').strip().isdigit()
    ]
    next_branch_no = str(max(numeric_nos, default=50000) + 1)[:10]
    prefix = (inst_type or 'org')[:3].lower()
    url_val = f"{prefix}-{uuid.uuid4().hex[:6]}"[:10]
    return next_branch_no, url_val
