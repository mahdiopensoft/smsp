"""National Yemen Educational Hierarchy & Exam Centers Seeder (ALL 22 Governorates & 349 Directorates).

Idempotently ensures:
  - 1 Governorate Education Office (company_level=30) for EVERY Yemeni Governorate (22 total)
  - 1 Directorate Education Office (company_level=40) for EVERY Directorate (349 total)
  - Boys & Girls Schools (company_level=50) per Directorate across all 22 Governorates
  - Exam Centers (`ExamCenter`, codes 1001+) across EVERY Directorate in Yemen (default ~750+ centers,
    scaling cleanly with `--centers-per-directorate`) while preserving existing offices, schools & centers.
"""
from __future__ import annotations

import uuid
from typing import Any

from django.core.management import CommandError
from django.core.management.color import no_style
from django.db import connection, transaction

from OpenSoftCoreV41.common.models.Branch import Organization
from OpenSoftCoreV41.common.models.Country import Country
from OpenSoftCoreV41.common.models.Directorate import Directorate
from OpenSoftCoreV41.common.models.Governorate import Governorate
from academic.models import AcademicYear, ExamCenter

_URBAN_DENSE_GOV_IDS = {1, 3, 12, 4, 8}  # الامانة، عدن، تعز، الحديدة، إب
_BOYS_SCHOOL_TITLES = [
    "الثورة النموذجية", "الوحدة الأساسية والثانوية", "سبتمبر للبنين", "الجمهورية للبنين",
    "النهضة للبنين", "الفجر الجديد للبنين", "الإصلاح للبنين", "التقدم للبنين",
    "ابن سيناء للبنين", "الخوارزمي للبنين",
]
_GIRLS_SCHOOL_TITLES = [
    "بلقيس النموذجية للبنات", "أروى للبنات", "خولة بنت الأزور للبنات", "الخنساء للبنات",
    "الزهراء للبنات", "عائشة للبنات", "فاطمة الزهراء للبنات", "أسماء للبنات",
    "الأمل للبنات", "النور للبنات",
]


def _make_org_defaults(
    *,
    name_ar: str,
    name_en: str,
    company_level: int,
    parent: Organization,
    branch_no: str,
    url: str,
    country_id: int | None,
    gov_id: int | None,
    dir_id: int | None = None,
    student_type: int = 1,
    sys_type: str = "access-login-role-school",
) -> Organization:
    return Organization(
        ex_id=uuid.uuid4(),
        name_ar=name_ar[:255],
        name_en=name_en[:255],
        company_level=company_level,
        type_of_main_system=sys_type,
        fk_parent_organization=parent,
        fk_parent_organization_ex_id=parent.ex_id,
        branch_no=branch_no[:10],
        url=url[:10],
        student_type=student_type,
        branch_type=1,
        fk_country_id=country_id,
        fk_governorate_id=gov_id,
        fk_directorate_id=dir_id,
        use_hijri_calendar=False,
        attendance_twice=False,
        default_password_for_students="123",
        default_user_name_for_students="student",
        default_password_for_employees="123",
        default_user_name_for_employees="employee",
        academic_id_length=12,
        is_deleted=False,
    )


def seed_yemen_national_centers(
    *,
    centers_per_directorate: int = 2,
    schools_per_center: int = 2,
    urban_bonus: int = 1,
    dry_run: bool = False,
    stdout=None,
    style=None,
) -> dict[str, Any]:
    """Ensure full 22-governorate, 349-directorate Yemen school & exam-center network."""
    centers_per_directorate = max(1, min(10, int(centers_per_directorate)))
    schools_per_center = max(1, min(6, int(schools_per_center)))
    urban_bonus = max(0, min(4, int(urban_bonus)))

    year = (
        AcademicYear.objects.filter(is_current=True, is_deleted=False).order_by("-id").first()
        or AcademicYear.objects.filter(is_deleted=False).order_by("-id").first()
    )
    if not year:
        raise CommandError("No active AcademicYear found. Run seed_hierarchy_from_json first.")

    ministry = (
        Organization.objects.filter(company_level=20, is_deleted=False).order_by("id").first()
        or Organization.objects.filter(company_level=10, is_deleted=False).order_by("id").first()
    )
    if not ministry:
        raise CommandError("Root Ministry Organization (company_level=20) not found. Run seed_hierarchy_from_json first.")

    yemen = Country.objects.filter(is_deleted=False).order_by("id").first()
    country_id = yemen.id if yemen else None
    govs = list(Governorate.objects.filter(is_deleted=False).order_by("id"))
    dirs = list(Directorate.objects.select_related("fk_governorate").filter(is_deleted=False).order_by("fk_governorate_id", "id"))
    if not govs or not dirs:
        raise CommandError("Governorates or Directorates missing in DB.")

    with transaction.atomic():
        # 1. Governorate offices (company_level=30)
        existing_l30_by_gov = {
            o.fk_governorate_id: o
            for o in Organization.objects.filter(company_level=30, is_deleted=False).order_by("id")
            if o.fk_governorate_id
        }
        used_b30 = set(Organization.objects.filter(company_level=30, is_deleted=False).values_list("branch_no", flat=True))
        new_l30 = []
        for g in govs:
            if g.id in existing_l30_by_gov:
                continue
            bn = f"G{g.id:03d}"
            while bn in used_b30:
                bn = f"G{g.id:02d}{len(used_b30) % 99:02d}"
            used_b30.add(bn)
            new_l30.append(_make_org_defaults(
                name_ar=f"مكتب التربية والتعليم — {g.name_ar}",
                name_en=f"Education Office - {g.name_en or g.id}",
                company_level=30, parent=ministry, branch_no=bn, url=f"gov-{g.id:02d}",
                country_id=country_id, gov_id=g.id, sys_type="access-login-role-unified-educational-platform",
            ))
        if new_l30:
            Organization.objects.bulk_create(new_l30, batch_size=500)
        l30_by_gov = {
            o.fk_governorate_id: o
            for o in Organization.objects.filter(company_level=30, is_deleted=False).order_by("id")
            if o.fk_governorate_id
        }

        # 2. Directorate offices (company_level=40)
        existing_l40_by_dir = {
            o.fk_directorate_id: o
            for o in Organization.objects.filter(company_level=40, is_deleted=False).order_by("id")
            if o.fk_directorate_id
        }
        used_b40 = set(Organization.objects.filter(company_level=40, is_deleted=False).values_list("branch_no", flat=True))
        new_l40 = []
        for d in dirs:
            if d.id in existing_l40_by_dir:
                continue
            parent_gov = l30_by_gov.get(d.fk_governorate_id) or ministry
            bn = f"D{d.id:04d}"
            while bn in used_b40:
                bn = f"D{len(used_b40) + 1000:05d}"
            used_b40.add(bn)
            g_name = d.fk_governorate.name_ar if d.fk_governorate else ""
            new_l40.append(_make_org_defaults(
                name_ar=f"إدارة التربية — {d.name_ar} ({g_name})",
                name_en=f"Directorate Office - {d.name_en or d.id}",
                company_level=40, parent=parent_gov, branch_no=bn, url=f"dir-{d.id:04d}",
                country_id=country_id, gov_id=d.fk_governorate_id, dir_id=d.id,
                sys_type="access-login-role-unified-educational-platform",
            ))
        if new_l40:
            Organization.objects.bulk_create(new_l40, batch_size=500)
        l40_by_dir = {
            o.fk_directorate_id: o
            for o in Organization.objects.filter(company_level=40, is_deleted=False).order_by("id")
            if o.fk_directorate_id
        }

        # 3. Schools (company_level=50) & ExamCenters per Directorate across ALL 22 Governorates
        existing_schools_by_dir: dict[int, list[Organization]] = {}
        for s in Organization.objects.filter(company_level=50, is_deleted=False).order_by("id"):
            if s.fk_directorate_id:
                existing_schools_by_dir.setdefault(s.fk_directorate_id, []).append(s)
        used_b50 = set(Organization.objects.filter(company_level=50, is_deleted=False).values_list("branch_no", flat=True))

        existing_centers_by_dir: dict[int, list[ExamCenter]] = {}
        used_center_codes: set[str] = set()
        used_center_names: set[str] = set()
        for c in ExamCenter.objects.filter(academic_year=year, is_deleted=False).order_by("id"):
            used_center_codes.add(str(c.code))
            used_center_names.add(str(c.name_ar))
            if c.directorate_id:
                existing_centers_by_dir.setdefault(c.directorate_id, []).append(c)

        new_schools: list[Organization] = []
        school_seq = 1
        for d in dirs:
            target_centers = centers_per_directorate + (urban_bonus if d.fk_governorate_id in _URBAN_DENSE_GOV_IDS else 0)
            target_schools = target_centers * schools_per_center
            cur_schools = existing_schools_by_dir.get(d.id, [])
            parent_dir = l40_by_dir.get(d.id) or l30_by_gov.get(d.fk_governorate_id) or ministry
            g_name = d.fk_governorate.name_ar if d.fk_governorate else ""
            for s_idx in range(len(cur_schools), target_schools):
                is_girls = (s_idx % 2 == 1)
                pool = _GIRLS_SCHOOL_TITLES if is_girls else _BOYS_SCHOOL_TITLES
                base_title = pool[(d.id + s_idx) % len(pool)]
                bn = f"N{school_seq:06d}"
                while bn in used_b50:
                    school_seq += 1
                    bn = f"N{school_seq:06d}"
                used_b50.add(bn)
                school_seq += 1
                new_schools.append(_make_org_defaults(
                    name_ar=f"مدرسة {base_title} — {d.name_ar} ({g_name}) #{s_idx + 1}",
                    name_en=f"School {d.id}-{s_idx + 1}",
                    company_level=50, parent=parent_dir, branch_no=bn, url=f"sc{school_seq:06d}",
                    country_id=country_id, gov_id=d.fk_governorate_id, dir_id=d.id,
                    student_type=2 if is_girls else 1,
                ))
        if new_schools:
            Organization.objects.bulk_create(new_schools, batch_size=500)

        schools_by_dir: dict[int, list[Organization]] = {}
        for s in Organization.objects.filter(company_level=50, is_deleted=False).order_by("id"):
            if s.fk_directorate_id:
                schools_by_dir.setdefault(s.fk_directorate_id, []).append(s)

        new_centers: list[ExamCenter] = []
        next_code = 1001
        for d in dirs:
            target_centers = centers_per_directorate + (urban_bonus if d.fk_governorate_id in _URBAN_DENSE_GOV_IDS else 0)
            cur_centers = existing_centers_by_dir.get(d.id, [])
            dir_schools = schools_by_dir.get(d.id, [])
            if not dir_schools:
                continue
            g_name = d.fk_governorate.name_ar if d.fk_governorate else ""
            for c_idx in range(len(cur_centers), target_centers):
                while str(next_code) in used_center_codes:
                    next_code += 1
                code_str = str(next_code)
                used_center_codes.add(code_str)
                next_code += 1
                host_school = dir_schools[(c_idx * schools_per_center) % len(dir_schools)]
                gender_tag = "بنات" if host_school.student_type == 2 else "بنين"
                c_name = f"مركز {d.name_ar} الامتحاني ({gender_tag}) #{c_idx + 1} — {g_name}"
                if c_name in used_center_names:
                    c_name = f"{c_name} [{code_str}]"
                used_center_names.add(c_name)
                new_centers.append(ExamCenter(
                    ex_id=uuid.uuid4(),
                    name_ar=c_name[:150],
                    code=code_str,
                    organization=host_school,
                    academic_year=year,
                    governorate_id=d.fk_governorate_id,
                    directorate_id=d.id,
                    students_capacity=450,
                    reserve_capacity=30,
                    committees_num=15,
                    teacher_committee_capacity=30,
                    is_active=True,
                    is_backup=False,
                    use_reserve_capacity=False,
                    is_deleted=False,
                ))
        if new_centers:
            ExamCenter.objects.bulk_create(new_centers, batch_size=500)

        totals = {
            "governorates": len(govs),
            "directorates": len(dirs),
            "l30_created": len(new_l30),
            "l40_created": len(new_l40),
            "schools_created": len(new_schools),
            "centers_created": len(new_centers),
            "total_l30": Organization.objects.filter(company_level=30, is_deleted=False).count(),
            "total_l40": Organization.objects.filter(company_level=40, is_deleted=False).count(),
            "total_schools": Organization.objects.filter(company_level=50, is_deleted=False).count(),
            "total_centers": ExamCenter.objects.filter(academic_year=year, is_deleted=False).count(),
        }
        msg = (
            f"Yemen National Centers ({'DRY-RUN' if dry_run else 'COMMITTED'}): "
            f"govs={totals['governorates']}, dirs={totals['directorates']} | "
            f"offices_L30+={totals['l30_created']} (total={totals['total_l30']}), "
            f"offices_L40+={totals['l40_created']} (total={totals['total_l40']}), "
            f"schools+={totals['schools_created']} (total={totals['total_schools']}), "
            f"exam_centers+={totals['centers_created']} (total={totals['total_centers']})"
        )
        if dry_run:
            transaction.set_rollback(True)
            if stdout:
                stdout.write((style.WARNING if style else str)(msg))
            return totals

    if connection.vendor == "postgresql":
        sqls = connection.ops.sequence_reset_sql(no_style(), [Organization, ExamCenter])
        if sqls:
            with connection.cursor() as cursor:
                for sql in sqls:
                    cursor.execute(sql)

    if stdout:
        stdout.write((style.SUCCESS if style else str)(msg))
    return totals
