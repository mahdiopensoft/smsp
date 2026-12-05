from django.db.models import Q


def parse_center_filters(request):
    """Extract numeric IDs and name/code tokens from exam_center query params."""
    raw_vals = (
        request.query_params.getlist('exam_center_id')
        or request.query_params.getlist('exam_center')
        or request.query_params.getlist('center_id')
        or [
            request.query_params.get('exam_center_id')
            or request.query_params.get('exam_center')
            or request.query_params.get('center_id')
            or ''
        ]
    )
    tokens = [
        p.strip()
        for item in raw_vals
        for p in str(item).split(',')
        if p.strip() and p.strip() != 'all'
    ]
    center_ids = [int(t) for t in tokens if t.isdigit()]
    center_tokens = [t for t in tokens if not t.isdigit()]
    return center_ids, center_tokens


def build_registration_center_q(center_ids, center_tokens):
    """Build a Q filter on StudentExamRegistration matching explicit or profile exam_center."""
    q = Q()
    if center_ids:
        q |= (
            Q(exam_center_id__in=center_ids) |
            Q(student_profile__exam_center_id__in=center_ids)
        )
    for tok in center_tokens:
        q |= (
            Q(exam_center__name_ar__icontains=tok) |
            Q(exam_center__code__icontains=tok) |
            Q(student_profile__exam_center__name_ar__icontains=tok) |
            Q(student_profile__exam_center__code__icontains=tok)
        )
    return q


def extract_reg_center_info(reg):
    """Return normalized exam center & committee metadata for a registration row."""
    center = getattr(reg, 'exam_center', None)
    if not center and getattr(reg, 'student_profile', None):
        center = getattr(reg.student_profile, 'exam_center', None)
    committee = getattr(reg, 'committee', None)
    return {
        "exam_center_id": center.id if center else None,
        "center_name": center.name_ar if center else None,
        "center_code": center.code if center else None,
        "committee_id": committee.id if committee else None,
        "committee_name": committee.name if committee else None,
    }
