"""Shared ExamCenter-first aggregation service for OMR Gradebook and Verification endpoints.

Groups `StudentExamRegistration` records by their real `ExamCenter`
(`Coalesce('exam_center_id', 'student_profile__exam_center_id')`), while preserving
full backwards compatibility with the response schema consumed by all OMR master views.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Optional, Tuple

from django.db.models import Avg, Count, Exists, OuterRef, Q
from django.db.models.functions import Coalesce

from academic.models.schools.ExamCenter import ExamCenter
from academic.utils.organization_helpers import infer_institution_type
from submissions.models.Submission import Submission
from omr.utils.center_helpers import build_registration_center_q, parse_center_filters


def _parse_id_csv(raw_value: Optional[str]) -> List[int]:
    if not raw_value or raw_value == "all":
        return []
    return [int(x) for x in str(raw_value).split(",") if x.strip().isdigit()]


def _format_students_count(count: int) -> str:
    if count == 1: return "طالب واحد"
    if count == 2: return "طالبان"
    return f"{count} طلاب" if 3 <= count <= 10 else f"{count} طالب"


def filter_regs_by_hierarchy(
    regs_qs,
    request,
    CoreOrg,
    apply_institution_filter: bool = True,
    apply_subject_fn=None,
) -> Tuple:
    """Apply office / directorate / school / exam_center / subject / search / sector filters."""
    search = request.query_params.get("search", "").strip()
    office_id = (
        request.query_params.get("office_id")
        or request.query_params.get("office")
        or request.query_params.get("governorate")
        or request.query_params.get("governorate_id")
    )
    directorate_id = request.query_params.get("directorate_id") or request.query_params.get("directorate")
    school_id = (
        request.query_params.get("school_id")
        or request.query_params.get("school")
        or request.query_params.get("organization_id")
    )
    institution_type = request.query_params.get("institution_type")
    subj_filter = request.query_params.get("subject") or request.query_params.get("subject_id")

    center_ids, center_tokens = parse_center_filters(request)
    if center_ids or center_tokens:
        regs_qs = regs_qs.filter(build_registration_center_q(center_ids, center_tokens))

    if apply_subject_fn and subj_filter and subj_filter != "all":
        s_ids, s_names = apply_subject_fn(subj_filter)
        if s_ids or s_names:
            s_q = Q(examVersion__exam__subject_id__in=s_ids)
            for sn in s_names:
                s_q |= (
                    Q(examVersion__exam__subject__name_ar__icontains=sn)
                    | Q(examVersion__exam__subject__name_en__icontains=sn)
                )
            regs_qs = regs_qs.filter(s_q)
    elif subj_filter and subj_filter != "all":
        if str(subj_filter).isdigit():
            regs_qs = regs_qs.filter(examVersion__exam__subject_id=int(subj_filter))
        else:
            regs_qs = regs_qs.filter(
                Q(examVersion__exam__subject__name_ar__icontains=subj_filter)
                | Q(examVersion__exam__subject__name_en__icontains=subj_filter)
            )

    if search:
        regs_qs = regs_qs.filter(
            Q(exam_center__name_ar__icontains=search)
            | Q(exam_center__code__icontains=search)
            | Q(student_profile__exam_center__name_ar__icontains=search)
            | Q(student_profile__exam_center__code__icontains=search)
            | Q(student_profile__organization__name_ar__icontains=search)
            | Q(student_profile__organization__name_en__icontains=search)
        )

    off_ids = _parse_id_csv(office_id)
    dir_ids = _parse_id_csv(directorate_id)
    sch_ids = _parse_id_csv(school_id)

    if sch_ids:
        matched_sch_names = list(CoreOrg.objects.filter(id__in=sch_ids, is_deleted=False).values_list("name_ar", flat=True))
        regs_qs = regs_qs.filter(
            Q(exam_center_id__in=sch_ids)
            | Q(student_profile__exam_center_id__in=sch_ids)
            | Q(student_profile__organization_id__in=sch_ids)
            | Q(student_profile__organization__name_ar__in=matched_sch_names)
        )
    elif dir_ids:
        core_dirs = CoreOrg.objects.filter(Q(id__in=dir_ids) | Q(fk_directorate_id__in=dir_ids), company_level=40)
        fk_dir_ids = list(core_dirs.exclude(fk_directorate_id__isnull=True).values_list("fk_directorate_id", flat=True))
        child_schools = CoreOrg.objects.filter(
            company_level=50, fk_parent_organization__in=core_dirs.values_list("id", flat=True), is_deleted=False
        )
        school_names = list(child_schools.values_list("name_ar", flat=True))
        dir_names = list(core_dirs.values_list("name_ar", flat=True))
        clean_names = [
            n.replace("إدارة التربية والتعليم - مديرية ", "").replace("إدارة التربية والتعليم - ", "").strip()
            for n in dir_names
        ]
        all_dir_ids = dir_ids + fk_dir_ids
        regs_qs = regs_qs.filter(
            Q(exam_center__directorate_id__in=all_dir_ids)
            | Q(student_profile__exam_center__directorate_id__in=all_dir_ids)
            | Q(student_profile__organization__name_ar__in=school_names)
            | Q(student_profile__directorate__name_ar__in=clean_names)
            | Q(student_profile__directorate__name_ar__in=dir_names)
            | Q(student_profile__directorate_id__in=all_dir_ids)
        )
    elif off_ids:
        core_offices = CoreOrg.objects.filter(Q(id__in=off_ids) | Q(fk_governorate_id__in=off_ids), company_level=30)
        gov_ids = list(core_offices.exclude(fk_governorate_id__isnull=True).values_list("fk_governorate_id", flat=True))
        core_off_ids = list(core_offices.values_list("id", flat=True))
        child_dirs = CoreOrg.objects.filter(company_level=40, fk_parent_organization__in=core_off_ids, is_deleted=False)
        child_schools = CoreOrg.objects.filter(
            company_level=50, fk_parent_organization__in=child_dirs.values_list("id", flat=True), is_deleted=False
        )
        school_names = list(child_schools.values_list("name_ar", flat=True))
        all_gov_ids = gov_ids + off_ids
        regs_qs = regs_qs.filter(
            Q(exam_center__governorate_id__in=all_gov_ids)
            | Q(student_profile__exam_center__governorate_id__in=all_gov_ids)
            | Q(student_profile__organization__name_ar__in=school_names)
            | Q(student_profile__directorate__fk_governorate_id__in=all_gov_ids)
        )

    if apply_institution_filter and institution_type and institution_type != "all":
        from academic.utils.organization_helpers import filter_students_by_institution_type

        regs_qs = filter_students_by_institution_type(
            regs_qs,
            institution_type,
            student_prefix="student_profile__",
            org_prefix="student_profile__organization__",
        )

    return regs_qs, institution_type


def _load_centers_meta(center_ids: List[int]) -> Dict[int, ExamCenter]:
    if not center_ids:
        return {}
    return {
        c.id: c
        for c in ExamCenter.objects.filter(id__in=center_ids).select_related(
            "governorate", "directorate", "organization"
        )
    }


def _load_org_geo_maps(CoreOrg) -> Dict[str, Tuple]:
    core_map = {}
    qs = CoreOrg.objects.filter(company_level=50, is_deleted=False).select_related(
        "fk_parent_organization", "fk_parent_organization__fk_parent_organization"
    )
    for cs in qs:
        d, o = cs.fk_parent_organization, (cs.fk_parent_organization.fk_parent_organization if cs.fk_parent_organization else None)
        d_name = d.name_ar.replace("إدارة التربية والتعليم - مديرية ", "").replace("إدارة التربية والتعليم - ", "").strip() if d else "—"
        g_name = o.name_ar.replace("مكتب التربية والتعليم - ", "").strip() if o else "—"
        core_map[cs.name_ar] = (d_name, g_name, cs.fk_parent_organization_id, o.id if o else None, d.fk_directorate_id if d else None, o.fk_governorate_id if o else None)
    return core_map


def aggregate_gradebook_by_center(regs_qs, CoreOrg, limit: Optional[int] = 200) -> List[Dict]:
    """Aggregate Gradebook metrics per real ExamCenter strictly in SQL (safe for 250k+ rows)."""
    annotated = regs_qs.annotate(eff_center_id=Coalesce("exam_center_id", "student_profile__exam_center_id"))
    agg_qs = (
        annotated.exclude(eff_center_id__isnull=True)
        .values("eff_center_id")
        .annotate(
            total_students=Count("id"),
            exams_count=Count("examVersion__exam_id", distinct=True),
            printed_count=Count("id", filter=Q(is_printed=True)),
        )
        .order_by("-total_students")
    )
    if limit:
        agg_qs = agg_qs[:limit]
    rows = list(agg_qs)
    center_ids = [r["eff_center_id"] for r in rows]
    if not center_ids:
        return []
    centers_meta = _load_centers_meta(center_ids)
    core_map = _load_org_geo_maps(CoreOrg)

    subs_base = (
        Submission.objects.filter(is_deleted=False, status=Submission.Status.COMPLETED)
        .annotate(eff_center_id=Coalesce("registration__exam_center_id", "registration__student_profile__exam_center_id"))
        .filter(eff_center_id__in=center_ids, registration__in=regs_qs)
    )
    subs_completed = dict(
        subs_base.values("eff_center_id").annotate(cnt=Count("registration_id", distinct=True)).values_list("eff_center_id", "cnt")
    )
    subs_scores = dict(
        subs_base.values("eff_center_id").annotate(avg=Avg("total_score")).values_list("eff_center_id", "avg")
    )
    subs_printed = {r["eff_center_id"]: int(r["printed_count"] or 0) for r in rows}

    # SQL GROUP BY instead of loading 250k+ full ORM registration objects into Python RAM
    ver_groups_by_center: Dict[int, Dict[int, Dict]] = defaultdict(dict)
    subjs_by_center: Dict[int, set] = defaultdict(set)
    for g in (
        annotated.filter(eff_center_id__in=center_ids)
        .exclude(examVersion__exam_id__isnull=True)
        .values(
            "eff_center_id",
            "examVersion__exam_id",
            "examVersion__exam__title",
            "examVersion__exam__uniqueCode",
            "examVersion__exam__models_mode",
            "examVersion__exam__subject__name_ar",
            "examVersion__versionCode",
        )
        .annotate(cnt=Count("id"))
    ):
        cid = g["eff_center_id"]
        ex_id = g["examVersion__exam_id"]
        sub_name = g["examVersion__exam__subject__name_ar"] or "عام"
        if g["examVersion__exam__subject__name_ar"]:
            subjs_by_center[cid].add(g["examVersion__exam__subject__name_ar"])
        if ex_id not in ver_groups_by_center[cid]:
            ver_groups_by_center[cid][ex_id] = {
                "id": ex_id,
                "title": g["examVersion__exam__title"] or "",
                "code": g["examVersion__exam__uniqueCode"] or "",
                "subject": sub_name,
                "models_mode": g["examVersion__exam__models_mode"] or "uniform",
                "versions_dict": {},
                "students_count": 0,
            }
        v_code = g["examVersion__versionCode"] or "A"
        cnt = int(g["cnt"] or 0)
        ver_groups_by_center[cid][ex_id]["versions_dict"][v_code] = (
            ver_groups_by_center[cid][ex_id]["versions_dict"].get(v_code, 0) + cnt
        )
        ver_groups_by_center[cid][ex_id]["students_count"] += cnt

    results: List[Dict] = []
    for r in rows:
        cid = r["eff_center_id"]
        center = centers_meta.get(cid)
        name = (center.name_ar if center else "") or f"مركز امتحاني #{cid}"
        host_org = center.organization if center else None
        host_name = host_org.name_ar if host_org else "—"

        dir_info = core_map.get(host_name, (None, None, None, None, None, None))
        dir_name = (center.directorate.name_ar if (center and center.directorate) else None) or dir_info[0] or "—"
        gov_name = (center.governorate.name_ar if (center and center.governorate) else None) or dir_info[1] or "—"
        dir_fk_id = (center.directorate_id if center else None) or dir_info[4]
        gov_fk_id = (center.governorate_id if center else None) or dir_info[5]

        tot = r["total_students"]
        comp = subs_completed.get(cid, 0)
        avg_sc = subs_scores.get(cid, 0.0) or 0.0
        prn = subs_printed.get(cid, 0)

        formatted_exams = []
        for edata in ver_groups_by_center.get(cid, {}).values():
            v_list = [{"code": c, "students_count": n} for c, n in sorted(edata["versions_dict"].items())]
            v_parts = [f"نموذج {c} ({_format_students_count(n)})" for c, n in sorted(edata["versions_dict"].items())]
            formatted_exams.append({
                "id": edata["id"],
                "title": edata["title"],
                "code": edata["code"],
                "subject": edata["subject"],
                "models_mode": edata["models_mode"],
                "students_count": edata["students_count"],
                "versions": v_list,
                "versions_summary": "، ".join(v_parts) if v_parts else "كافة النماذج",
            })

        subjs = sorted(subjs_by_center.get(cid, set()))
        results.append({
            "id": cid, "exam_center_id": cid, "is_exam_center": True,
            "center_code": center.code if center else "", "center_name": name, "name": name,
            "host_school_name": host_name,
            "institution_type": infer_institution_type(sys_type=getattr(host_org, "type_of_main_system", None), company_level=getattr(host_org, "company_level", None)),
            "directorate_id": dir_info[2] or dir_fk_id, "fk_directorate_id": dir_fk_id,
            "office_id": dir_info[3] or gov_fk_id, "governorate_id": gov_fk_id or dir_info[3], "fk_governorate_id": gov_fk_id,
            "directorate_name": dir_name, "governorate_name": gov_name,
            "total_students": tot, "exams_count": len(formatted_exams), "subjects": subjs,
            "subject_name": subjs[0] if len(subjs) == 1 else (", ".join(subjs[:2]) + ("..." if len(subjs) > 2 else "") if subjs else "—"),
            "primary_subject": subjs[0] if subjs else "—", "exams": formatted_exams,
            "completed_count": comp, "absent_count": max(0, tot - comp),
            "completion_rate": round((comp / max(1, tot)) * 100, 1) if tot > 0 else 0.0,
            "average_score": round(float(avg_sc), 1), "printed_count": prn,
            "printed_rate": round((prn / max(1, tot)) * 100, 1) if tot > 0 else 0.0,
            "print_status": "printed" if (prn > 0 and prn == tot) else ("partial" if prn > 0 else "none"),
        })
    return results


def aggregate_verification_by_center(regs_qs, CoreOrg, limit: int = 100) -> List[Dict]:
    """Aggregate Verification metrics per real ExamCenter."""
    annotated = regs_qs.annotate(eff_center_id=Coalesce("exam_center_id", "student_profile__exam_center_id"))
    rows = list(
        annotated.exclude(eff_center_id__isnull=True)
        .values("eff_center_id")
        .annotate(
            total_students=Count("id", distinct=True),
            exams_count=Count("examVersion__exam_id", distinct=True),
        )
        .order_by("-total_students")[:limit]
    )
    center_ids = [r["eff_center_id"] for r in rows]
    centers_meta = _load_centers_meta(center_ids)
    core_map = _load_org_geo_maps(CoreOrg)

    if not center_ids:
        return []
    subs_qs = (
        Submission.objects.filter(is_deleted=False, registration__in=regs_qs)
        .annotate(eff_center_id=Coalesce("registration__exam_center_id", "registration__student_profile__exam_center_id"))
        .filter(eff_center_id__in=center_ids)
    )
    subs_scanned = dict(subs_qs.values("eff_center_id").annotate(cnt=Count("registration_id", distinct=True)).values_list("eff_center_id", "cnt"))
    subs_completed = dict(
        subs_qs.filter(status=Submission.Status.COMPLETED)
        .values("eff_center_id")
        .annotate(cnt=Count("registration_id", distinct=True))
        .values_list("eff_center_id", "cnt")
    )
    subs_printed = dict(
        annotated.filter(eff_center_id__in=center_ids, is_printed=True)
        .values("eff_center_id")
        .annotate(cnt=Count("id"))
        .values_list("eff_center_id", "cnt")
    )
    has_sub = Submission.objects.filter(registration_id=OuterRef("pk"), is_deleted=False)
    subs_missing = dict(
        annotated.filter(eff_center_id__in=center_ids, is_printed=True)
        .annotate(_has_sub=Exists(has_sub))
        .filter(_has_sub=False)
        .values("eff_center_id")
        .annotate(cnt=Count("id"))
        .values_list("eff_center_id", "cnt")
    )

    results: List[Dict] = []
    for r in rows:
        cid = r["eff_center_id"]
        center = centers_meta.get(cid)
        name = (center.name_ar if center else "") or f"مركز امتحاني #{cid}"
        host_org = center.organization if center else None
        host_name = host_org.name_ar if host_org else "—"
        dir_info = core_map.get(host_name, (None, None, None, None, None, None))
        d_name = (center.directorate.name_ar if (center and center.directorate) else None) or dir_info[0] or "—"
        g_name = (center.governorate.name_ar if (center and center.governorate) else None) or dir_info[1] or "—"
        tot = r["total_students"]
        scn = subs_scanned.get(cid, 0)
        prn = subs_printed.get(cid, 0)
        comp = subs_completed.get(cid, 0)
        missing = subs_missing.get(cid, 0)
        results.append({
            "id": cid,
            "exam_center_id": cid,
            "is_exam_center": True,
            "center_code": center.code if center else "",
            "center_name": name,
            "name": name,
            "school_name": name,
            "host_school_name": host_name,
            "institution_type": infer_institution_type(
                sys_type=getattr(host_org, "type_of_main_system", None),
                company_level=getattr(host_org, "company_level", None),
            ),
            "directorate_name": d_name,
            "governorate_name": g_name,
            "exams_count": r["exams_count"],
            "total_students": tot,
            "printed_count": prn,
            "scanned_count": scn,
            "completed_count": comp,
            "missing_count": missing,
            "absent_count": max(0, tot - scn),
            "completion_rate": round((scn / max(1, tot)) * 100, 1) if tot > 0 else 0.0,
        })
    return results
