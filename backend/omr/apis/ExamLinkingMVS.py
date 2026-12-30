from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Count, Avg, Q
from exams.serializers.Exam import ExamSerializer

from exams.models.Exam import Exam
from exams.models.ExamVersion import ExamVersion
from exams.models.ExamQuestionOrder import ExamQuestionOrder
from exams.models.StudentExamRegistration import StudentExamRegistration
from exams.utils.attendance import resolve_attendance_meta
from submissions.models.Submission import Submission
from omr.services.exam_linking_filters import (
    apply_exam_linking_filters,
    build_registration_directorate_q,
    build_registration_governorate_q,
    resolve_directorate_scope,
    resolve_governorate_scope,
    resolve_subject_filter,
)
from omr.services.envelope_lookup_service import build_exam_center_display_map
from omr.services.envelope_receipt_service import (
    build_exam_envelope_summary_map,
    get_unprinted_approved_exams_count,
    list_exam_envelopes_payload,
    receive_exam_envelope,
)
from omr.utils.center_helpers import (
    build_registration_center_q,
    extract_reg_center_info,
    parse_center_filters,
)
from OpenSoftCoreV41.common.models.Branch import Organization as CoreOrg

class ExamLinkingMVS(AllMVS):
    """Dedicated ViewSet for linking Generated Exams with OMR Scanning & Grading (/api/omr/exam-linking/)."""
    queryset = Exam.objects.all()
    serializer_class = ExamSerializer

    @staticmethod
    def _resolve_subject_filter(subj_val, institution_type=None):
        univ_ids, school_ids, exact_names, text_names = resolve_subject_filter(subj_val, institution_type)
        return list(set(univ_ids + school_ids)), list(set(exact_names + text_names))

    def list(self, request):
        """
        List all generated exams with OMR statistics, versions, and grading status.
        Optimized: batch annotations to avoid N+1 queries.
        """
        # بوابة الحوكمة الصارمة لنظام التصحيح:
        # لا يدخل إلى شاشات الاستلام والتصحيح إلا الاختبار الذي اكتملت طباعته رسمياً (OMRPrintOrder = completed).
        # يُسمح بتجاوز البوابة فقط عبر ?include_unprinted=1 لأدوات التصميم/المختبر التجريبي.
        from exams.models.ExamDistribution import ExamDistribution
        from omr.models.OMRPrintOrder import OMRPrintOrder
        include_unprinted = str(request.query_params.get('include_unprinted', '')).strip().lower() in ('1', 'true', 'yes')
        distributed_exam_ids = ExamDistribution.objects.filter(
            is_deleted=False
        ).exclude(
            status=ExamDistribution.Status.CANCELLED
        ).values_list('exam_id', flat=True).distinct()

        qs = Exam.objects.filter(
            is_deleted=False,
            is_approved=True,
        ).filter(
            Q(creation_mode='imported_models') | Q(id__in=distributed_exam_ids)
        ).select_related(
            'subject', 'school_subject', 'year', 'governorate', 'directorate'
        ).order_by('-created_at')

        hidden_unprinted_count = get_unprinted_approved_exams_count()
        if not include_unprinted:
            qs = qs.filter(
                omr_print_order__status=OMRPrintOrder.Status.COMPLETED,
                omr_print_order__is_deleted=False,
            )

        require_received = str(request.query_params.get('require_received', '')).strip().lower() in ('1', 'true', 'yes')
        if require_received:
            from omr.services.envelope_bulk_receipt_service import get_exam_ids_ready_for_scanning
            ready_ids = get_exam_ids_ready_for_scanning()
            qs = qs.filter(id__in=ready_ids)

        qs, filtered_dir_name, filtered_sch_name = apply_exam_linking_filters(qs, request)
        exams = list(qs[:100])
        exam_ids = [e.id for e in exams]
        center_param = request.query_params.get('center_id')
        envelope_summary_map = build_exam_envelope_summary_map(exam_ids, center_id=center_param)
        exam_center_display_map = build_exam_center_display_map(exam_ids, center_param)

        # ── خريطة الهيكل الإداري والمؤسسي المعتمد CoreOrg (محافظات ومديريات ومدارس) ──
        core_schools = CoreOrg.objects.filter(company_level=50, is_deleted=False).select_related(
            'fk_parent_organization', 'fk_parent_organization__fk_parent_organization'
        )
        core_map = {}
        for cs in core_schools:
            d_name = cs.fk_parent_organization.name_ar.replace('إدارة التربية والتعليم - مديرية ', '').replace('إدارة التربية والتعليم - ', '').strip() if cs.fk_parent_organization else ''
            g_name = cs.fk_parent_organization.fk_parent_organization.name_ar.replace('مكتب التربية والتعليم - ', '').strip() if (cs.fk_parent_organization and cs.fk_parent_organization.fk_parent_organization) else ''
            if 'امانه' in g_name.replace('أ', 'ا').lower() or 'أمانة' in g_name:
                g_name = 'أمانة العاصمة'
            core_map[cs.name_ar.strip()] = {'directorate': d_name, 'governorate': g_name}

        # ── Batch fetch scopes & regional assignments ──
        scopes_by_exam = {}
        try:
            from exams.models.ExamTargetScope import ExamTargetScope
            for ts in ExamTargetScope.objects.filter(exam_id__in=exam_ids, is_deleted=False).select_related('governorate', 'directorate', 'organization'):
                eid = ts.exam_id
                if eid not in scopes_by_exam:
                    scopes_by_exam[eid] = {'governorates': set(), 'directorates': set(), 'schools': set()}
                if ts.governorate:
                    g = ts.governorate.name_ar.replace('مكتب التربية والتعليم - ', '').strip()
                    if 'امانه' in g.replace('أ', 'ا').lower() or 'أمانة' in g: g = 'أمانة العاصمة'
                    scopes_by_exam[eid]['governorates'].add(g)
                if ts.directorate:
                    scopes_by_exam[eid]['directorates'].add(ts.directorate.name_ar.replace('إدارة التربية والتعليم - مديرية ', '').replace('إدارة التربية والتعليم - ', '').strip())
                if ts.organization:
                    scopes_by_exam[eid]['schools'].add(ts.organization.name_ar.strip())
        except Exception:
            pass

        assignments_by_exam = {}
        try:
            from exams.models.ExamModelRegionAssignment import ExamModelRegionAssignment
            for mra in ExamModelRegionAssignment.objects.filter(exam_id__in=exam_ids, is_deleted=False).select_related('governorate', 'directorate', 'organization'):
                eid = mra.exam_id
                if eid not in assignments_by_exam:
                    assignments_by_exam[eid] = {}
                gidx = mra.model_group_index or 0
                if gidx not in assignments_by_exam[eid]:
                    assignments_by_exam[eid][gidx] = []
                r_name = mra.directorate.name_ar.replace('إدارة التربية والتعليم - مديرية ', '').replace('إدارة التربية والتعليم - ', '').strip() if mra.directorate else (mra.organization.name_ar.strip() if mra.organization else (mra.governorate.name_ar.replace('مكتب التربية والتعليم - ', '').strip() if mra.governorate else ''))
                if r_name and r_name not in assignments_by_exam[eid][gidx]:
                    assignments_by_exam[eid][gidx].append(r_name)
        except Exception:
            pass

        # ── Batch fetch versions + question counts + model groups ──
        versions_by_exam = {}
        groups_by_exam = {}
        try:
            all_versions = list(ExamVersion.objects.filter(
                exam_id__in=exam_ids, is_deleted=False
            ).values('id', 'exam_id', 'versionCode', 'model_group_index', 'difficulty_profile', 'difficulty_distribution').order_by('exam_id', 'model_group_index', 'versionCode'))

            version_ids = [v['id'] for v in all_versions]
            q_counts = dict(
                ExamQuestionOrder.objects.filter(examVersion_id__in=version_ids, is_deleted=False)
                .values('examVersion_id')
                .annotate(c=Count('id'))
                .values_list('examVersion_id', 'c')
            )
            for v in all_versions:
                v['q_count'] = q_counts.get(v['id'], 0)
                eid = v['exam_id']
                versions_by_exam.setdefault(eid, []).append(v)

                # Group tracking
                gidx = v.get('model_group_index') or 0
                if eid not in groups_by_exam:
                    groups_by_exam[eid] = {}
                if gidx not in groups_by_exam[eid]:
                    diff_p = v.get('difficulty_profile') or 'mixed'
                    diff_ar = 'صعب' if diff_p == 'hard' else ('سهل' if diff_p == 'easy' else ('متوسط' if diff_p == 'medium' else ('متوازن' if diff_p == 'balanced' else 'متنوع')))
                    groups_by_exam[eid][gidx] = {
                        'group_index': gidx,
                        'name': f"مجموعة {gidx + 1}",
                        'difficulty_profile': diff_p,
                        'difficulty_profile_ar': diff_ar,
                        'difficulty_distribution': v.get('difficulty_distribution') or {},
                        'versions': [],
                        'target_regions': [],
                    }
                groups_by_exam[eid][gidx]['versions'].append(v['versionCode'])
        except Exception:
            pass

        # ── Batch fetch submission counts ──
        sub_totals = {}
        sub_completed = {}
        sub_needs_review = {}
        try:
            for row in (Submission.objects.filter(exam_id__in=exam_ids, is_deleted=False)
                        .values('exam_id', 'status').annotate(c=Count('id'))):
                eid, st, cnt = row['exam_id'], row['status'], row['c']
                sub_totals[eid] = sub_totals.get(eid, 0) + cnt
                if st == 'completed':
                    sub_completed[eid] = cnt
                elif st == 'needs_review':
                    sub_needs_review[eid] = cnt
        except Exception:
            pass

        # ── Batch fetch registered student counts and institutions ──
        reg_counts = {}
        regs_geo_by_exam = {}
        try:
            for row in (StudentExamRegistration.objects.filter(
                examVersion__exam_id__in=exam_ids, is_deleted=False
            ).values(
                'examVersion__exam_id',
                'student_profile__organization__name_ar',
                'student_profile__directorate__name_ar',
                'student_profile__directorate__fk_governorate__name_ar'
            )):
                eid = row['examVersion__exam_id']
                reg_counts[eid] = reg_counts.get(eid, 0) + 1

                if eid not in regs_geo_by_exam:
                    regs_geo_by_exam[eid] = {'schools': set(), 'directorates': set(), 'governorates': set()}

                sch = row.get('student_profile__organization__name_ar')
                if sch:
                    clean_sch = sch.strip()
                    regs_geo_by_exam[eid]['schools'].add(clean_sch)
                    if clean_sch in core_map:
                        if core_map[clean_sch]['directorate']:
                            regs_geo_by_exam[eid]['directorates'].add(core_map[clean_sch]['directorate'])
                        if core_map[clean_sch]['governorate']:
                            regs_geo_by_exam[eid]['governorates'].add(core_map[clean_sch]['governorate'])

                d_name = row.get('student_profile__directorate__name_ar')
                if d_name:
                    regs_geo_by_exam[eid]['directorates'].add(
                        d_name.replace('إدارة التربية والتعليم - مديرية ', '').replace('إدارة التربية والتعليم - ', '').strip()
                    )
                g_name = row.get('student_profile__directorate__fk_governorate__name_ar')
                if g_name:
                    g = g_name.replace('مكتب التربية والتعليم - ', '').strip()
                    if 'امانه' in g.replace('أ', 'ا').lower() or 'أمانة' in g: g = 'أمانة العاصمة'
                    regs_geo_by_exam[eid]['governorates'].add(g)
        except Exception:
            pass

        # ── Batch fetch print orders ──
        print_orders_map = {}
        try:
            from omr.models.OMRPrintOrder import OMRPrintOrder
            for po in OMRPrintOrder.objects.filter(exam_id__in=exam_ids, is_deleted=False):
                print_orders_map[po.exam_id] = {
                    "id": po.id,
                    "order_number": po.order_number,
                    "exam_id": po.exam_id,
                    "status": po.status,
                    "scheduled_print_date": po.scheduled_print_date.strftime("%Y-%m-%d") if po.scheduled_print_date else "",
                    "press_name": po.press_name,
                    "return_reason": po.return_reason or "",
                    "return_notes": po.return_notes or "",
                    "advance_reason": po.advance_reason or "",
                    "advance_auth_doc": po.advance_auth_doc or "",
                    "batch_id": po.batch_id or "",
                    "responsible_officer": po.responsible_officer or "",
                    "reprinted_count": po.reprinted_count,
                    "created_at": po.created_at.strftime("%Y-%m-%d %H:%M:%S") if po.created_at else "",
                }
        except Exception:
            pass

        results = []
        for exam in exams:
            versions_data = versions_by_exam.get(exam.id, [])
            max_q = max((v['q_count'] for v in versions_data), default=0)

            # ── 1. المحافظة (محددة ومفصولة بدقة) ──
            govs = set()
            if exam.governorate:
                g = exam.governorate.name_ar.replace('مكتب التربية والتعليم - ', '').strip()
                if 'امانه' in g.replace('أ', 'ا').lower() or 'أمانة' in g: g = 'أمانة العاصمة'
                govs.add(g)
            if exam.id in scopes_by_exam:
                govs.update(scopes_by_exam[exam.id]['governorates'])
            if exam.id in regs_geo_by_exam:
                govs.update(regs_geo_by_exam[exam.id]['governorates'])
            gov_list = sorted([g for g in govs if g])
            primary_gov = gov_list[0] if gov_list else "كافة المحافظات"

            # ── 2. المديرية (محددة ومفصولة بدقة) ──
            dirs = set()
            if exam.directorate:
                d = exam.directorate.name_ar.replace('إدارة التربية والتعليم - مديرية ', '').replace('إدارة التربية والتعليم - ', '').strip()
                dirs.add(d)
            if exam.id in scopes_by_exam:
                dirs.update(scopes_by_exam[exam.id]['directorates'])
            if exam.id in regs_geo_by_exam:
                dirs.update(regs_geo_by_exam[exam.id]['directorates'])
            dir_list = sorted([d for d in dirs if d])
            primary_dir = "، ".join(dir_list[:2]) if dir_list else "كافة المديريات"

            # ── 3. المركز الامتحاني / المدرسة (محددة ومفصولة بدقة) ──
            schs = set()
            if exam.id in scopes_by_exam:
                schs.update(scopes_by_exam[exam.id]['schools'])
            if exam.id in regs_geo_by_exam:
                schs.update(regs_geo_by_exam[exam.id]['schools'])
            sch_list = sorted([s for s in schs if s])

            # خريطة المدارس والمراكز التابعة لكل مديرية في هذا الاختبار
            schools_by_dir = {}
            for s in sch_list:
                d = core_map.get(s, {}).get('directorate') or primary_dir
                schools_by_dir.setdefault(d, []).append(s)

            # ── ضبط العرض التلقائي بدقة حسب الفلتر النشط ──
            if filtered_dir_name and filtered_dir_name in schools_by_dir:
                active_dir = filtered_dir_name
                matching_schs = schools_by_dir[filtered_dir_name]
                active_sch = matching_schs[0]
                active_sch_count = len(matching_schs)
                active_sch_list = matching_schs
            elif filtered_sch_name and filtered_sch_name in sch_list:
                active_sch = filtered_sch_name
                active_sch_count = 1
                active_sch_list = [filtered_sch_name]
                active_dir = core_map.get(filtered_sch_name, {}).get('directorate') or primary_dir
            else:
                active_dir = primary_dir
                active_sch = sch_list[0] if sch_list else "جميع مراكز المديرية"
                active_sch_count = len(sch_list)
                active_sch_list = sch_list

            # ── 4. مجموعات النماذج والتوزيع المناطقي ──
            model_groups = []
            is_advanced_mode = getattr(exam, 'models_mode', 'uniform') == 'advanced'

            # مجموعات الصعوبة تظهر فقط إذا كان الاختبار قد تم إنشاؤه بنمط متقدم ومناطقي (Advanced Mode)
            if is_advanced_mode and groups_by_exam.get(exam.id):
                exam_groups_dict = groups_by_exam.get(exam.id, {})
                assign_dict = assignments_by_exam.get(exam.id, {})
                cfg_groups = []
                if exam.model_groups_config and isinstance(exam.model_groups_config, list):
                    cfg_groups = exam.model_groups_config

                for gidx, gdata in sorted(exam_groups_dict.items()):
                    target_regs = list(assign_dict.get(gidx, []))
                    if not target_regs and gidx < len(cfg_groups):
                        cfg = cfg_groups[gidx]
                        if isinstance(cfg, dict):
                            if 'regions' in cfg and isinstance(cfg['regions'], list):
                                target_regs.extend(cfg['regions'])
                            elif 'directorates' in cfg and isinstance(cfg['directorates'], list):
                                target_regs.extend(cfg['directorates'])

                    gdata['target_regions'] = target_regs
                    gdata['target_regions_str'] = "، ".join(target_regs) if target_regs else "كافة المراكز المعتمدة للاختبار"
                    gdata['models_str'] = "، ".join(gdata['versions'])
                    model_groups.append(gdata)

            scope_parts = []
            if primary_gov and primary_gov != "كافة المحافظات": scope_parts.append(primary_gov)
            if active_dir and active_dir != "كافة المديريات": scope_parts.append(active_dir)
            scope_geo = " • ".join(scope_parts) if scope_parts else "عام لجميع المحافظات"

            results.append({
                "id": exam.id,
                "title": exam.title,
                "uniqueCode": exam.uniqueCode,
                "institution_type": exam.institution_type,
                "institution_type_display": exam.get_institution_type_display() if hasattr(exam, 'get_institution_type_display') else ("معاهد وتدريب مهني" if exam.institution_type == 'institute' else ("جامعي" if exam.institution_type == 'university' else "مدرسي")),
                "subject_id": exam.subject_id,
                "subject_name": getattr(exam.subject, 'name_ar', None) if exam.subject else None,
                "year_id": exam.year_id,
                "year_name": (exam.year.hijri_year + "هـ - " + exam.year.gregorian_year + "م") if (exam.year and getattr(exam.year, 'hijri_year', None) and getattr(exam.year, 'gregorian_year', None)) else (getattr(exam.year, 'gregorian_year', None) or (str(exam.year) if exam.year else None)),
                # الأعمدة الثلاثة المستقلة والمفصولة تماماً (المحدثة ديناميكياً حسب الفلتر)
                "governorate": primary_gov,
                "governorates_list": gov_list,
                "governorates_count": len(gov_list),
                "directorate": active_dir,
                "directorates_list": dir_list,
                "directorates_count": len(dir_list),
                "school_center": active_sch,
                "primary_school": active_sch,
                "schools": active_sch_list,
                "schools_list": active_sch_list,
                "schools_count": active_sch_count,
                "all_schools_count": len(sch_list),
                "all_schools_list": sch_list,
                "schools_by_directorate": schools_by_dir,
                # النماذج والتوزيع المناطقي المتقدم (فقط عند Advanced Mode)
                "models_mode": getattr(exam, 'models_mode', 'uniform') or 'uniform',
                "model_groups": model_groups,
                "scope_geo": scope_geo,
                "created_at": exam.created_at.strftime("%Y-%m-%d %H:%M") if exam.created_at else "",
                "versions_count": len(versions_data),
                "versions": [{"id": v['id'], "versionCode": v['versionCode'], "questions_count": v['q_count']} for v in versions_data],
                "total_questions": max_q,
                "submissions_total": sub_totals.get(exam.id, 0),
                "submissions_completed": sub_completed.get(exam.id, 0),
                "submissions_needs_review": sub_needs_review.get(exam.id, 0),
                "average_score": 0.0,
                "default_template": "OMR_YEMEN_180" if max_q > 60 else "OMR_YEMEN_60",
                "has_answer_keys": len(versions_data) > 0 and max_q > 0,
                "registered_students_count": reg_counts.get(exam.id, 0),
                **exam_center_display_map.get(exam.id, {}),
                **envelope_summary_map.get(exam.id, {}),
                "print_order": print_orders_map.get(exam.id),
                "order_status": print_orders_map[exam.id]["status"] if exam.id in print_orders_map else "pending",
                "order_number": print_orders_map[exam.id]["order_number"] if exam.id in print_orders_map else f"PRN-REQ-{exam.uniqueCode or exam.id}",
                "scheduled_print_date": print_orders_map[exam.id]["scheduled_print_date"] if exam.id in print_orders_map else "",
                "press_name": print_orders_map[exam.id]["press_name"] if exam.id in print_orders_map else "المطبعة السرية المركزية (ديوان الوزارة)",
                "return_reason": print_orders_map[exam.id]["return_reason"] if exam.id in print_orders_map else "",
                "return_notes": print_orders_map[exam.id]["return_notes"] if exam.id in print_orders_map else "",
            })

        if str(request.query_params.get('split_by_center', '')).strip().lower() in ('1', 'true', 'yes'):
            from omr.services.exam_linking_center_rows import expand_exam_results_by_center
            results = expand_exam_results_by_center(
                results, center_param,
                directorate_param=request.query_params.get('directorate') or request.query_params.get('directorate_id'),
                governorate_param=request.query_params.get('governorate') or request.query_params.get('governorate_id'),
            )

        return Response({
            "success": True,
            "count": len(results),
            "strict_print_gate": not include_unprinted,
            "hidden_unprinted_count": hidden_unprinted_count,
            "results": results
        })

    @action(detail=False, methods=['get'], url_path='subjects')
    def available_subjects(self, request):
        """
        قائمة المواد الدراسية المعتمدة بالاختبارات المصدرة لفلترة شاشات الطباعة والرصد.
        """
        subjects_qs = Exam.objects.filter(is_deleted=False, subject__isnull=False).values(
            'subject_id', 'subject__name_ar', 'subject__name_en'
        ).distinct()
        results = []
        seen_ids = set()
        for s in subjects_qs:
            sid = s['subject_id']
            name_ar = s['subject__name_ar'] or ''
            name_en = s['subject__name_en'] or ''
            if not name_ar and not name_en:
                continue
            if sid not in seen_ids:
                results.append({
                    "id": sid,
                    "name": name_ar or name_en,
                    "name_ar": name_ar,
                    "name_en": name_en
                })
                seen_ids.add(sid)

            if name_ar:
                try:
                    from academic.models.schools.SchoolSubject import SchoolSubject
                    for ss in SchoolSubject.objects.filter(name_ar=name_ar, is_deleted=False):
                        if ss.id not in seen_ids:
                            results.append({
                                "id": ss.id,
                                "name": ss.name_ar,
                                "name_ar": ss.name_ar,
                                "name_en": getattr(ss, 'name_en', '')
                            })
                            seen_ids.add(ss.id)
                except Exception:
                    pass
                try:
                    from academic.models.universities.UniversitySubject import UniversitySubject
                    for us in UniversitySubject.objects.filter(name_ar=name_ar, is_deleted=False):
                        if us.id not in seen_ids:
                            results.append({
                                "id": us.id,
                                "name": us.name_ar,
                                "name_ar": us.name_ar,
                                "name_en": getattr(us, 'name_en', '')
                            })
                            seen_ids.add(us.id)
                except Exception:
                    pass

        return Response({"success": True, "results": results})

    def retrieve(self, request, pk=None):
        """
        Get full linking details of an exam, including all its versions,
        questions, options, and model answer keys.
        """
        try:
            exam = Exam.objects.select_related(
                'subject', 'year', 'governorate', 'directorate',
                'class_track__level', 'class_track__track', 'examSchedule'
            ).get(pk=pk, is_deleted=False)
        except Exam.DoesNotExist:
            return Response({"success": False, "message": "الاختبار غير موجود"}, status=status.HTTP_404_NOT_FOUND)

        if not getattr(exam, 'is_approved', False):
            return Response({
                "success": False,
                "message": "هذا الاختبار ما زال مسوّدة غير معتمدة؛ لا يمكن فتحه في منظومة OMR أو المطبعة قبل الاعتماد."
            }, status=status.HTTP_400_BAD_REQUEST)

        if getattr(exam, 'creation_mode', 'bank_generated') != 'imported_models':
            from exams.models.ExamDistribution import ExamDistribution
            has_dist = ExamDistribution.objects.filter(
                exam=exam, is_deleted=False
            ).exclude(status=ExamDistribution.Status.CANCELLED).exists()
            if not has_dist:
                return Response({
                    "success": False,
                    "message": "الاختبارات المولّدة من بنك الأسئلة يجب توزيعها أولاً من شاشة «توزيع وتصدير الاختبارات» قبل الدخول للطباعة وOMR."
                }, status=status.HTTP_400_BAD_REQUEST)

        # Stage / Track representation
        stage_name = None
        if exam.class_track:
            parts = []
            if hasattr(exam.class_track, 'level') and exam.class_track.level and exam.class_track.level.name_ar:
                parts.append(exam.class_track.level.name_ar)
            if hasattr(exam.class_track, 'track') and exam.class_track.track and exam.class_track.track.name_ar:
                parts.append(f"({exam.class_track.track.name_ar})")
            if parts:
                stage_name = " ".join(parts)

        # Academic Year representation
        year_name = None
        if exam.year:
            parts = []
            if getattr(exam.year, 'hijri_year', None):
                parts.append(f"{exam.year.hijri_year}هـ")
            if getattr(exam.year, 'gregorian_year', None):
                parts.append(f"{exam.year.gregorian_year}م")
            year_name = " - ".join(parts) if parts else str(exam.year)

        # Schedule / Time representation
        exam_date = None
        day_name = None
        time_allowed = None
        exam_time = None
        if exam.examSchedule:
            if exam.examSchedule.date:
                exam_date = exam.examSchedule.date.strftime("%Y/%m/%d")
                arabic_days = ['الإثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت', 'الأحد']
                try:
                    day_name = arabic_days[exam.examSchedule.date.weekday()]
                except Exception:
                    day_name = None
            if exam.examSchedule.duration:
                dur = exam.examSchedule.duration
                hours = dur // 60
                mins = dur % 60
                time_parts = []
                if hours > 0:
                    if hours == 1:
                        time_parts.append("ساعة واحدة")
                    elif hours == 2:
                        time_parts.append("ساعتان")
                    elif 3 <= hours <= 10:
                        time_parts.append(f"{hours} ساعات")
                    else:
                        time_parts.append(f"{hours} ساعة")
                if mins > 0:
                    time_parts.append(f"{mins} دقيقة")
                time_allowed = " و".join(time_parts) if time_parts else f"{dur} دقيقة"
                exam_time = time_allowed

        gov_name = exam.governorate.name_ar if exam.governorate else None
        dir_name = exam.directorate.name_ar if exam.directorate else None

        from bank.models.Answer import Answer
        from exams.models.ExamQuestionOrder import ExamQuestionOrder
        from django.db.models import Prefetch

        versions = ExamVersion.objects.filter(
            exam=exam,
            is_deleted=False
        ).prefetch_related(
            Prefetch(
                'question_orders',
                queryset=ExamQuestionOrder.objects.filter(is_deleted=False).select_related(
                    'question'
                ).prefetch_related(
                    Prefetch(
                        'question__options',
                        queryset=Answer.objects.filter(is_deleted=False).order_by('order_index', 'id')
                    )
                ).order_by('orderIndex', 'id'),
                to_attr='_active_q_orders'
            )
        ).order_by('sequence_order', 'versionCode', 'id')

        letters = ['A', 'B', 'C', 'D', 'E', 'F']
        arabic_letters = ['أ', 'ب', 'ج', 'د', 'هـ', 'و']

        versions_details = []
        for v in versions:
            q_orders = getattr(v, '_active_q_orders', [])
            questions_list = []
            answer_key = {}

            for qo in q_orders:
                q = qo.question
                opts = list(q.options.all())
                options_data = []
                correct_letter = 'A'
                correct_arabic = 'أ'

                for idx, opt in enumerate(opts):
                    opt_letter = letters[idx] if idx < len(letters) else chr(65 + idx)
                    opt_ar = arabic_letters[idx] if idx < len(arabic_letters) else str(idx + 1)
                    if opt.isTrue:
                        correct_letter = opt_letter
                        correct_arabic = opt_ar

                    options_data.append({
                        "id": opt.id,
                        "orderIndex": opt.order_index,
                        "letter": opt_letter,
                        "arabic_letter": opt_ar,
                        "text": opt.text,
                        "image": opt.image.url if opt.image else None,
                        "isTrue": opt.isTrue,
                    })

                is_tf = (q.questionType in ['True/False', 'true_false', 'صح وخطأ']) or (q.isTrue is not None)
                if is_tf:
                    if not options_data:
                        options_data = [
                            {"id": f"tf_{q.id}_1", "orderIndex": 1, "letter": "A", "arabic_letter": "صح", "text": "صح / صواب", "image": None, "isTrue": q.isTrue is True},
                            {"id": f"tf_{q.id}_2", "orderIndex": 2, "letter": "B", "arabic_letter": "خطأ", "text": "خطأ", "image": None, "isTrue": q.isTrue is False},
                        ]
                    correct_letter = 'A' if q.isTrue is True else ('B' if q.isTrue is False else correct_letter)
                    correct_arabic = 'صح' if q.isTrue is True else ('خطأ' if q.isTrue is False else correct_arabic)

                answer_key[str(qo.orderIndex)] = correct_letter
                assigned_mark = float(
                    qo.assigned_mark if qo.assigned_mark is not None else (q.defaultMark or 1.0)
                )

                questions_list.append({
                    "id": q.id,
                    "orderIndex": qo.orderIndex,
                    "content": q.content,
                    "image": q.image.url if q.image else None,
                    "sectionHeader": getattr(q, 'section_header', None) or "",
                    "questionType": 'true_false' if is_tf else q.questionType,
                    "choicesCount": len(options_data),
                    "bloomLevel": q.bloomLevel,
                    "assignedMark": assigned_mark,
                    "isTrue": q.isTrue,
                    "answerText": q.answerText,
                    "correctLetter": correct_letter,
                    "correctArabic": correct_arabic,
                    "options": options_data,
                })

            versions_details.append({
                "id": v.id,
                "versionCode": v.versionCode,
                "sequence_order": getattr(v, 'sequence_order', 1),
                "display_label": getattr(v, 'display_label', None) or v.versionCode,
                "key_status": getattr(v, 'key_status', 'DRAFT'),
                "questionsCount": len(questions_list),
                "answerKey": answer_key,
                "questions": questions_list,
            })

        # Recent Submissions for this exam
        recent_subs = []
        for s in Submission.objects.filter(exam=exam, is_deleted=False).select_related('registration', 'registration__student_profile', 'exam_version').order_by('-created_at')[:50]:
            s_name = ""
            seat_no = ""
            if s.registration:
                seat_no = s.registration.seatNumber
                if s.registration.student_profile and s.registration.student_profile.name_ar:
                    s_name = s.registration.student_profile.name_ar
                elif s.registration.student:
                    s_name = s.registration.student.first_name or s.registration.student.username
            if not s_name and s.layout_result:
                s_name = s.layout_result.get("student_name", "")
            if not seat_no and s.layout_result:
                seat_no = s.layout_result.get("seat_number", "")

            recent_subs.append({
                "id": s.id,
                "seat_number": seat_no,
                "student_name": s_name,
                "version_code": s.exam_version.versionCode if s.exam_version else "",
                "status": s.status,
                "score": s.total_score,
                "confidence": s.overall_confidence,
                "created_at": s.created_at.strftime("%Y-%m-%d %H:%M") if s.created_at else "",
            })

        # Registered Students for this exam (filtered by school, directorate, or office if specified)
        st_qs = StudentExamRegistration.objects.filter(
            examVersion__exam=exam, is_deleted=False
        ).select_related(
            'student_profile__organization', 'student_profile__directorate', 'student_profile__exam_center', 'exam_center', 'committee', 'envelope', 'student', 'examVersion'
        )

        center_ids, center_tokens = parse_center_filters(request)
        if center_ids or center_tokens:
            st_qs = st_qs.filter(build_registration_center_q(center_ids, center_tokens))

        req_school = request.query_params.get('school_id') or request.query_params.get('school') or request.query_params.get('organization')
        req_directorate = request.query_params.get('directorate_id') or request.query_params.get('directorate')
        req_office = request.query_params.get('office_id') or request.query_params.get('office')

        if req_school and req_school != 'all':
            sch_ids = [int(x) for x in str(req_school).split(',') if x.strip().isdigit()]
            matched_sch_names = []
            if sch_ids:
                core_schs = CoreOrg.objects.filter(id__in=sch_ids, is_deleted=False)
                matched_sch_names.extend(list(core_schs.values_list('name_ar', flat=True)))
            else:
                matched_sch_names.append(str(req_school).strip())

            st_qs = st_qs.filter(
                Q(student_profile__organization_id__in=sch_ids) |
                Q(student_profile__organization__name_ar__in=matched_sch_names)
            )
        elif req_directorate and req_directorate != 'all':
            dir_names, child_school_names, fk_dir_ids, _ = resolve_directorate_scope(
                req_directorate, is_org_id=False
            )
            st_qs = st_qs.filter(
                build_registration_directorate_q(dir_names, child_school_names, fk_dir_ids)
            )
        elif req_office and req_office != 'all':
            gov_names, child_school_names, gov_ids = resolve_governorate_scope(
                req_office, is_org_id=True
            )
            st_qs = st_qs.filter(
                build_registration_governorate_q(gov_names, child_school_names, gov_ids)
            )

        st_qs = st_qs.only(
            'id', 'seatNumber', 'secretNumber', 'isPresent', 'is_printed', 'printed_at', 'print_batch',
            'exam_center__id', 'exam_center__name_ar', 'exam_center__code',
            'committee__id', 'committee__name',
            'envelope__id', 'envelope__envelope_code',
            'student_profile__name_ar', 'student_profile__organization__name_ar', 'student_profile__organization__id',
            'student_profile__exam_center__id', 'student_profile__exam_center__name_ar', 'student_profile__exam_center__code',
            'student_profile__directorate__name_ar',
            'student__username', 'student__first_name', 'student__last_name',
            'examVersion__versionCode',
        ).order_by('seatNumber')
        total_st_count = st_qs.count()
        students_list = []
        schools_involved_set = set()
        for reg in st_qs:
            if reg.student_profile and reg.student_profile.name_ar:
                s_name = reg.student_profile.name_ar
            elif reg.student:
                st = reg.student
                s_name = getattr(st, 'get_full_name', lambda: '')() or f"{st.first_name or ''} {st.last_name or ''}".strip() or st.username
            else:
                s_name = None
            inst_name = reg.student_profile.organization.name_ar if (reg.student_profile and reg.student_profile.organization) else None
            inst_id = reg.student_profile.organization.id if (reg.student_profile and reg.student_profile.organization) else None
            if inst_name:
                schools_involved_set.add(inst_name)
            st_dir = reg.student_profile.directorate.name_ar if (reg.student_profile and reg.student_profile.directorate) else dir_name
            st_photo = None

            v_code = reg.examVersion.versionCode
            c_info = extract_reg_center_info(reg)
            students_list.append({
                "id": reg.id,
                "student_name": s_name,
                "seat_number": reg.seatNumber,
                "secret_number": reg.secretNumber or None,
                "student_photo": st_photo,
                "model_code": v_code,
                "school_name": inst_name,
                "school_id": inst_id,
                "exam_center_id": c_info["exam_center_id"],
                "center_name": c_info["center_name"],
                "center_code": c_info["center_code"],
                "committee_id": c_info["committee_id"],
                "committee_name": c_info["committee_name"],
                "envelope_id": reg.envelope_id,
                "envelope_code": reg.envelope.envelope_code if reg.envelope else None,
                "governorate": gov_name,
                "directorate": st_dir,
                "is_present": reg.isPresent,
                "attendance_status": resolve_attendance_meta(reg.isPresent, is_printed=reg.is_printed)[0],
                "attendance_label": resolve_attendance_meta(reg.isPresent, is_printed=reg.is_printed)[1],
                "attendance_color": resolve_attendance_meta(reg.isPresent, is_printed=reg.is_printed)[2],
                "is_printed": reg.is_printed,
                "printed_at": reg.printed_at.strftime("%Y-%m-%d %H:%M:%S") if reg.printed_at else None,
                "print_batch": reg.print_batch,
                "barcode_value": f"EXAM_{exam.id}_VER_{v_code}_SEAT_{reg.seatNumber}",
                "qr_value": f"{exam.uniqueCode}|{v_code}|{reg.seatNumber}|{reg.secretNumber or ''}",
            })

        auxiliary_assets = []
        try:
            from exams.models.ExamModelImportBatch import ExamModelImportBatch
            for b in ExamModelImportBatch.objects.filter(exam=exam, is_deleted=False).order_by('-created_at'):
                rep = b.validation_report or {}
                for a in (rep.get("shared_auxiliary_assets") or []):
                    if isinstance(a, dict) and a.get("image"):
                        auxiliary_assets.append(a)
        except Exception:
            pass

        return Response({
            "success": True,
            "exam": {
                "id": exam.id,
                "title": exam.title,
                "uniqueCode": exam.uniqueCode,
                "creation_mode": getattr(exam, 'creation_mode', 'bank_generated'),
                "is_approved": bool(getattr(exam, 'is_approved', False)),
                "auxiliary_assets": auxiliary_assets,
                "institution_type": exam.institution_type,
                "institution_type_display": exam.get_institution_type_display() if hasattr(exam, 'get_institution_type_display') else ("معاهد وتدريب مهني" if exam.institution_type == 'institute' else ("جامعي" if exam.institution_type == 'university' else "مدرسي")),
                "subject_name": getattr(exam.subject, 'name_ar', str(exam.subject)) if exam.subject else None,
                "stage_name": stage_name,
                "year_name": year_name,
                "governorate": gov_name,
                "directorate": dir_name,
                "exam_date": exam_date,
                "day_name": day_name,
                "time_allowed": time_allowed,
                "exam_time": exam_time,
                "envelope_no": getattr(exam, 'envelope_no', None),
                "created_at": exam.created_at.strftime("%Y-%m-%d %H:%M") if exam.created_at else "",
            },
            "versions": versions_details,
            "registered_students_count": len(students_list),
            "total_registered_count": total_st_count,
            "printed_count": sum(1 for s in students_list if s.get("is_printed")),
            "schools": sorted(list(schools_involved_set)),
            "registered_students": students_list,
            "recent_submissions": recent_subs,
        })

    @action(detail=True, methods=['get'], url_path='students')
    def get_students(self, request, pk=None):
        return self._fetch_paginated_students(request, pk)

    @action(detail=True, methods=['get'], url_path='registered-students')
    def get_registered_students(self, request, pk=None):
        return self._fetch_paginated_students(request, pk)

    def _fetch_paginated_students(self, request, pk=None):
        """
        Returns registered students for a specific exam with full backend pagination,
        search, version filtering, and school filtering.
        """
        try:
            exam = Exam.objects.get(pk=pk, is_deleted=False)
        except Exam.DoesNotExist:
            return Response({"success": False, "message": "الاختبار غير موجود"}, status=status.HTTP_404_NOT_FOUND)

        if not getattr(exam, 'is_approved', False):
            return Response({
                "success": False,
                "message": "هذا الاختبار ما زال مسوّدة غير معتمدة؛ لا يمكن فتحه في منظومة OMR أو المطبعة قبل الاعتماد."
            }, status=status.HTTP_400_BAD_REQUEST)

        if getattr(exam, 'creation_mode', 'bank_generated') != 'imported_models':
            from exams.models.ExamDistribution import ExamDistribution
            has_dist = ExamDistribution.objects.filter(
                exam=exam, is_deleted=False
            ).exclude(status=ExamDistribution.Status.CANCELLED).exists()
            if not has_dist:
                return Response({
                    "success": False,
                    "message": "الاختبارات المولّدة من بنك الأسئلة يجب توزيعها أولاً من شاشة «توزيع وتصدير الاختبارات» قبل الدخول للطباعة وOMR."
                }, status=status.HTTP_400_BAD_REQUEST)

        registrations = StudentExamRegistration.objects.filter(
            examVersion__exam=exam,
            is_deleted=False
        ).select_related(
            'student_profile',
            'student_profile__organization',
            'student_profile__exam_center',
            'student_profile__directorate',
            'exam_center',
            'committee',
            'envelope',
            'student',
            'examVersion'
        ).only(
            'id', 'seatNumber', 'secretNumber', 'isPresent', 'is_printed', 'printed_at', 'print_batch',
            'exam_center__id', 'exam_center__name_ar', 'exam_center__code',
            'committee__id', 'committee__name',
            'envelope__id', 'envelope__envelope_code',
            'student_profile__name_ar', 'student_profile__organization__name_ar', 'student_profile__organization__id',
            'student_profile__exam_center__id', 'student_profile__exam_center__name_ar', 'student_profile__exam_center__code',
            'student_profile__directorate__name_ar',
            'student__username', 'student__first_name', 'student__last_name',
            'examVersion__versionCode',
        )

        center_ids, center_tokens = parse_center_filters(request)
        if center_ids or center_tokens:
            registrations = registrations.filter(build_registration_center_q(center_ids, center_tokens))

        # 1. Filter by Model Code / Version
        version = request.query_params.get('version') or request.query_params.get('model_code') or request.query_params.get('versionCode')
        if version and version != 'all':
            registrations = registrations.filter(examVersion__versionCode=version)

        # 2. Filter by School / Organization / Directorate / Office
        req_school = request.query_params.get('school_id') or request.query_params.get('school') or request.query_params.get('school_name') or request.query_params.get('organization')
        req_directorate = request.query_params.get('directorate_id') or request.query_params.get('directorate')
        req_office = request.query_params.get('office_id') or request.query_params.get('office')

        if req_school and req_school != 'all':
            sch_q = Q()
            if str(req_school).isdigit():
                sch_id = int(req_school)
                sch_q |= Q(student_profile__organization_id=sch_id)
                core_sch = CoreOrg.objects.filter(id=sch_id, is_deleted=False).first()
                if core_sch and core_sch.name_ar:
                    sch_q |= Q(student_profile__organization__name_ar=core_sch.name_ar)
            else:
                sch_q |= Q(student_profile__organization__name_ar=str(req_school).strip())
            registrations = registrations.filter(sch_q)
        elif req_directorate and req_directorate != 'all':
            dir_names, child_school_names, fk_dir_ids, _ = resolve_directorate_scope(
                req_directorate, is_org_id=False
            )
            registrations = registrations.filter(
                build_registration_directorate_q(dir_names, child_school_names, fk_dir_ids)
            )
        elif req_office and req_office != 'all':
            gov_names, child_school_names, gov_ids = resolve_governorate_scope(
                req_office, is_org_id=True
            )
            registrations = registrations.filter(
                build_registration_governorate_q(gov_names, child_school_names, gov_ids)
            )

        # 3. Search query
        search = request.query_params.get('search')
        if search and search.strip():
            s = search.strip()
            registrations = registrations.filter(
                Q(seatNumber__icontains=s) |
                Q(secretNumber__icontains=s) |
                Q(student_profile__name_ar__icontains=s) |
                Q(student_profile__name_en__icontains=s) |
                Q(student_profile__academic_number__icontains=s) |
                Q(student_profile__organization__name_ar__icontains=s) |
                Q(student_profile__directorate__name_ar__icontains=s)
            )

        # 4. Ordering
        registrations = registrations.order_by('examVersion__versionCode', 'seatNumber')

        total_students_count = registrations.count()

        # 5. Pagination Parameters
        try:
            page_num = int(request.query_params.get('page', 1) or 1)
        except (ValueError, TypeError):
            page_num = 1
        try:
            page_size = int(request.query_params.get('page_size', request.query_params.get('perPage', 10)) or 10)
        except (ValueError, TypeError):
            page_size = 10

        page_size = max(1, min(page_size, 100))
        page_num = max(1, page_num)

        # Extract available schools and centers only on initial page load (page 1)
        schools_list = []
        centers_list = []
        schools_by_center = {}
        if page_num == 1:
            base_meta_qs = StudentExamRegistration.objects.filter(
                examVersion__exam=exam, is_deleted=False
            ).order_by()
            dir_param = str(request.query_params.get('directorate_id', '')).strip()
            if dir_param.isdigit():
                did = int(dir_param)
                base_meta_qs = base_meta_qs.filter(
                    Q(exam_center__directorate_id=did)
                    | Q(exam_center__isnull=True, student_profile__exam_center__directorate_id=did)
                )
            seen_centers = {}
            school_set = set()
            for r_ec_id, r_ec_name, r_ec_code, p_ec_id, p_ec_name, p_ec_code, s_name in base_meta_qs.values_list(
                'exam_center_id', 'exam_center__name_ar', 'exam_center__code',
                'student_profile__exam_center_id', 'student_profile__exam_center__name_ar', 'student_profile__exam_center__code',
                'student_profile__organization__name_ar',
            ).distinct():
                cid = r_ec_id or p_ec_id
                cname = r_ec_name or p_ec_name
                ccode = r_ec_code or p_ec_code or ''
                if cid and cname and cid not in seen_centers:
                    seen_centers[cid] = {"id": cid, "name": cname, "code": ccode}
                if s_name:
                    clean_s = s_name.strip()
                    school_set.add(clean_s)
                    if cid:
                        schools_by_center.setdefault(str(cid), set()).add(clean_s)
            schools_list = sorted(school_set)
            centers_list = sorted(seen_centers.values(), key=lambda x: (str(x["code"]), x["name"]))
            schools_by_center = {k: sorted(v) for k, v in schools_by_center.items()}

        start = (page_num - 1) * page_size
        end = start + page_size
        paged_regs = list(registrations[start:end])
        paged_reg_ids = [r.id for r in paged_regs]
        scanned_reg_ids = set(
            Submission.objects.filter(registration_id__in=paged_reg_ids, is_deleted=False)
            .values_list('registration_id', flat=True)
        ) if paged_reg_ids else set()

        students_data = []
        gov_name = exam.governorate.name_ar if exam.governorate else ""
        for reg in paged_regs:
            profile = reg.student_profile
            if profile and profile.name_ar:
                s_name = profile.name_ar
            elif reg.student:
                st = reg.student
                s_name = getattr(st, 'get_full_name', lambda: '')() or f"{st.first_name or ''} {st.last_name or ''}".strip() or st.username
            else:
                s_name = f"طالب ({reg.seatNumber})"

            inst_name = profile.organization.name_ar if (profile and profile.organization) else None
            inst_id = profile.organization.id if (profile and profile.organization) else None
            dir_name = profile.directorate.name_ar if (profile and profile.directorate) else (exam.directorate.name_ar if exam.directorate else None)
            v_code = reg.examVersion.versionCode if reg.examVersion else "-"
            st_photo = None
            c_info = extract_reg_center_info(reg)

            att_code, att_label, att_color = resolve_attendance_meta(
                reg.isPresent,
                is_printed=bool(reg.is_printed or (reg.envelope and reg.envelope.omr_printed)),
                has_submission=(reg.id in scanned_reg_ids),
            )
            students_data.append({
                "id": reg.id,
                "student_name": s_name,
                "seat_number": reg.seatNumber,
                "secret_number": reg.secretNumber or None,
                "student_photo": st_photo,
                "model_code": v_code,
                "school_name": inst_name,
                "school_id": inst_id,
                "exam_center_id": c_info["exam_center_id"],
                "center_name": c_info["center_name"],
                "center_code": c_info["center_code"],
                "committee_id": c_info["committee_id"],
                "committee_name": c_info["committee_name"],
                "envelope_id": reg.envelope_id,
                "envelope_code": reg.envelope.envelope_code if reg.envelope else None,
                "governorate": gov_name or None,
                "directorate": dir_name,
                "is_present": reg.isPresent,
                "attendance_status": att_code,
                "attendance_label": att_label,
                "attendance_color": att_color,
                "is_printed": bool(reg.is_printed or (reg.envelope and reg.envelope.omr_printed)),
                "printed_at": reg.printed_at.strftime("%Y-%m-%d %H:%M:%S") if reg.printed_at else None,
                "print_batch": reg.print_batch,
                "barcode_value": f"EXAM_{exam.id}_VER_{v_code}_SEAT_{reg.seatNumber}",
                "qr_value": f"{exam.uniqueCode}|{v_code}|{reg.seatNumber}|{reg.secretNumber or ''}",
            })

        num_pages = max(1, (total_students_count // page_size) + (1 if total_students_count % page_size else 0))

        return Response({
            "success": True,
            "results": students_data,
            "students": students_data,
            "count": total_students_count,
            "schools": schools_list,
            "centers": centers_list,
            "schools_by_center": schools_by_center,
            "pagination": {
                "count": total_students_count,
                "num_pages": num_pages,
                "current_page": page_num,
                "page_size": page_size,
                "per_page": page_size,
                "total": total_students_count,
            }
        })

    @action(detail=True, methods=['get'], url_path='answer-keys')
    def get_all_answer_keys(self, request, pk=None):
        """
        Quick endpoint to get just the answer keys of all models for this exam.
        Returns: { "A": {"1":"A","2":"B",...}, "B": {...} }
        """
        try:
            exam = Exam.objects.get(pk=pk, is_deleted=False)
        except Exam.DoesNotExist:
            return Response({"success": False, "message": "الاختبار غير موجود"}, status=status.HTTP_404_NOT_FOUND)

        if not getattr(exam, 'is_approved', False):
            return Response({
                "success": False,
                "message": "هذا الاختبار ما زال مسوّدة غير معتمدة؛ لا يمكن فتحه في منظومة OMR أو المطبعة قبل الاعتماد."
            }, status=status.HTTP_400_BAD_REQUEST)

        if getattr(exam, 'creation_mode', 'bank_generated') != 'imported_models':
            from exams.models.ExamDistribution import ExamDistribution
            has_dist = ExamDistribution.objects.filter(
                exam=exam, is_deleted=False
            ).exclude(status=ExamDistribution.Status.CANCELLED).exists()
            if not has_dist:
                return Response({
                    "success": False,
                    "message": "الاختبارات المولّدة من بنك الأسئلة يجب توزيعها أولاً من شاشة «توزيع وتصدير الاختبارات» قبل الدخول للطباعة وOMR."
                }, status=status.HTTP_400_BAD_REQUEST)

        versions = ExamVersion.objects.filter(
            exam=exam,
            is_deleted=False
        ).prefetch_related('question_orders__question__options')

        result = {}
        marks_result = {}
        for v in versions:
            v_key = {}
            v_marks = {}
            for qo in v.question_orders.filter(is_deleted=False).order_by('orderIndex'):
                q = qo.question
                opts = list(q.options.filter(is_deleted=False))
                ans = 'A'
                for idx, opt in enumerate(opts):
                    if opt.isTrue:
                        ans = chr(65 + idx)
                        break
                if (q.questionType in ['True/False', 'true_false', 'صح وخطأ']) or (q.isTrue is not None):
                    ans = 'A' if q.isTrue is True else ('B' if q.isTrue is False else ans)
                q_id_str = str(qo.orderIndex)
                v_key[q_id_str] = ans
                v_marks[q_id_str] = float(q.defaultMark or 1.0)

            result[v.versionCode] = v_key
            marks_result[v.versionCode] = v_marks

        return Response({
            "success": True,
            "exam_id": exam.id,
            "exam_title": exam.title,
            "keys_by_version": result,
            "marks_by_version": marks_result,
        })

    @action(detail=True, methods=['post'], url_path='seed-students')
    def seed_sample_students(self, request, pk=None):
        """
        تسجيل وربط الطلاب الفعليين المقيدين في النظام التعليمي بهذا الاختبار
        باستخدام أرقام القيد والأرقام الأكاديمية الرسمية الحقيقية (بدون أرقام جلوس وهمية).
        """
        try:
            exam = Exam.objects.get(pk=pk, is_deleted=False)
        except Exam.DoesNotExist:
            return Response({"success": False, "message": "الاختبار غير موجود"}, status=status.HTTP_404_NOT_FOUND)

        if not getattr(exam, 'is_approved', False):
            return Response({
                "success": False,
                "message": "هذا الاختبار ما زال مسوّدة غير معتمدة؛ لا يمكن فتحه في منظومة OMR أو المطبعة قبل الاعتماد."
            }, status=status.HTTP_400_BAD_REQUEST)

        if getattr(exam, 'creation_mode', 'bank_generated') != 'imported_models':
            from exams.models.ExamDistribution import ExamDistribution
            has_dist = ExamDistribution.objects.filter(
                exam=exam, is_deleted=False
            ).exclude(status=ExamDistribution.Status.CANCELLED).exists()
            if not has_dist:
                return Response({
                    "success": False,
                    "message": "الاختبارات المولّدة من بنك الأسئلة يجب توزيعها أولاً من شاشة «توزيع وتصدير الاختبارات» قبل الدخول للطباعة وOMR."
                }, status=status.HTTP_400_BAD_REQUEST)

        versions = list(exam.versions.filter(is_deleted=False).order_by('versionCode'))
        if not versions:
            return Response({"success": False, "message": "يجب توليد نماذج للاختبار أولاً"}, status=status.HTTP_400_BAD_REQUEST)

        from academic.models.common.Student import Student
        from django.contrib.auth import get_user_model
        User = get_user_model()

        # 1. تصفية الطلاب الفعليين المنتظمين المرتبطين بمستوى ومؤسسة هذا الاختبار
        students_qs = Student.objects.filter(is_active=True).select_related('organization', 'user', 'directorate', 'class_track')

        # فلترة حسب نوع المؤسسة
        if exam.institution_type:
            from academic.utils.organization_helpers import filter_students_by_institution_type
            org_students = filter_students_by_institution_type(students_qs, exam.institution_type)
            if org_students.exists():
                students_qs = org_students

        # فلترة دقيقة حسب مسار وصف الاختبار إن وجد
        if exam.class_track_id:
            track_students = students_qs.filter(class_track_id=exam.class_track_id)
            if track_students.exists():
                students_qs = track_students

        db_students = list(students_qs[:100])
        if not db_students:
            return Response({
                "success": False,
                "message": "لا يوجد طلاب مقيدين في النظام لهذه المرحلة أو المسار. يرجى تسجيل الطلاب في شؤون الطلاب أولاً."
            }, status=status.HTTP_400_BAD_REQUEST)

        created_count = 0
        updated_count = 0

        from exams.services.exam_registration_service import (
            resolve_registration_seat_and_center,
            resolve_student_seat_assignment_map,
        )
        seat_map = resolve_student_seat_assignment_map([s.id for s in db_students], getattr(exam, 'year_id', None))

        for idx, student_obj in enumerate(db_students):
            version = versions[idx % len(versions)]
            user = student_obj.user
            if not user:
                username = f"std_{student_obj.academic_number or student_obj.id}"
                user, _ = User.objects.get_or_create(
                    username=username,
                    defaults={
                        "first_name": student_obj.name_ar,
                        "fk_user_type_id": 4,
                    }
                )
                student_obj.user = user
                student_obj.save(update_fields=['user'])

            fallback_seat = f"{exam.uniqueCode}-{str(idx + 1).zfill(4)}"
            fallback_secret = str(1000 + idx + 1)
            seat_no, secret_no, exam_center_id, committee_id = resolve_registration_seat_and_center(
                student_obj,
                assignment=seat_map.get(student_obj.id),
                fallback_seat=fallback_seat,
                fallback_secret=fallback_secret,
            )

            reg, created = StudentExamRegistration.objects.get_or_create(
                student=user,
                examVersion=version,
                defaults={
                    "student_profile": student_obj,
                    "exam_center_id": exam_center_id,
                    "committee_id": committee_id,
                    "seatNumber": seat_no,
                    "secretNumber": secret_no,
                    "isPresent": True,
                }
            )
            if created:
                created_count += 1
            else:
                update_fields = []
                if reg.seatNumber != seat_no:
                    reg.seatNumber = seat_no
                    update_fields.append('seatNumber')
                if reg.student_profile != student_obj:
                    reg.student_profile = student_obj
                    update_fields.append('student_profile')
                if exam_center_id and reg.exam_center_id != exam_center_id:
                    reg.exam_center_id = exam_center_id
                    update_fields.append('exam_center')
                if committee_id and reg.committee_id != committee_id:
                    reg.committee_id = committee_id
                    update_fields.append('committee')
                if update_fields:
                    reg.save(update_fields=update_fields)
                    updated_count += 1

        return Response({
            "success": True,
            "message": f"تم تسجيل ومطابقة {created_count + updated_count} طالباً فعلياً بالرقم الأكاديمي المعتمد بنجاح",
            "created_count": created_count,
            "updated_count": updated_count,
        })

    @action(detail=True, methods=['post'], url_path='mark-printed')
    def mark_printed(self, request, pk=None):
        """
        Mark specific, next unprinted slice, or all registered students as 'printed'.
        Ensures:
        1. Atomic transaction to preserve database integrity.
        2. Idempotency by batch_id / request token.
        3. Prevention of duplicate batch assignments (only unprinted students are assigned).
        4. Cumulative calculation of printed vs total students directly from the database.
        5. Proper synchronization of OMRPrintOrder status (READY, PRINTING, COMPLETED).
        """
        from django.db import transaction
        from django.utils import timezone
        from omr.models.OMRPrintOrder import OMRPrintOrder

        try:
            exam = Exam.objects.get(pk=pk, is_deleted=False)
        except Exam.DoesNotExist:
            return Response({"success": False, "message": "الاختبار غير موجود"}, status=status.HTTP_404_NOT_FOUND)

        if not getattr(exam, 'is_approved', False):
            return Response({
                "success": False,
                "message": "هذا الاختبار ما زال مسوّدة غير معتمدة؛ لا يمكن فتحه في منظومة OMR أو المطبعة قبل الاعتماد."
            }, status=status.HTTP_400_BAD_REQUEST)

        if getattr(exam, 'creation_mode', 'bank_generated') != 'imported_models':
            from exams.models.ExamDistribution import ExamDistribution
            has_dist = ExamDistribution.objects.filter(
                exam=exam, is_deleted=False
            ).exclude(status=ExamDistribution.Status.CANCELLED).exists()
            if not has_dist:
                return Response({
                    "success": False,
                    "message": "الاختبارات المولّدة من بنك الأسئلة يجب توزيعها أولاً من شاشة «توزيع وتصدير الاختبارات» قبل الدخول للطباعة وOMR."
                }, status=status.HTTP_400_BAD_REQUEST)

        student_ids = request.data.get('student_ids')
        count = request.data.get('count')
        batch_id = request.data.get('batch_id')
        notes = request.data.get('notes', '')
        is_reprint = bool(request.data.get('is_reprint', False))
        target_is_printed = request.data.get('is_printed', True)

        now = timezone.now()

        # Generate a structured unique batch_id if none provided
        if not batch_id:
            batch_id = f"PRN-BAT-{exam.uniqueCode or exam.id}-{now.strftime('%Y%m%d%H%M%S')}"

        with transaction.atomic():
            base_qs = StudentExamRegistration.objects.filter(examVersion__exam=exam, is_deleted=False)
            total_registered = base_qs.count()

            # 1. Handle un-marking (e.g. toggle off in roster)
            if target_is_printed is False:
                if isinstance(student_ids, list) and student_ids:
                    unmarked_count = base_qs.filter(id__in=student_ids).update(
                        is_printed=False, printed_at=None, print_batch=None
                    )
                else:
                    unmarked_count = 0

                total_printed = base_qs.filter(is_printed=True).count()
                remaining_count = max(0, total_registered - total_printed)
                is_completed = (total_registered > 0 and total_printed >= total_registered)
                print_status = 'full' if is_completed else ('partial' if total_printed > 0 else 'ready')
                printed_rate = round((total_printed / max(1, total_registered)) * 100, 1)

                try:
                    ord_obj = OMRPrintOrder.objects.filter(exam=exam, is_deleted=False).first()
                    if ord_obj:
                        ord_obj.status = OMRPrintOrder.Status.COMPLETED if is_completed else (
                            OMRPrintOrder.Status.PRINTING if total_printed > 0 else OMRPrintOrder.Status.READY
                        )
                        ord_obj.save()
                except Exception:
                    pass

                return Response({
                    "success": True,
                    "message": f"تم إلغاء تأشير طباعة {unmarked_count} طالب بنجاح",
                    "batch_id": batch_id,
                    "updated_count": unmarked_count,
                    "batch_printed_count": unmarked_count,
                    "total_printed_count": total_printed,
                    "total_registered_count": total_registered,
                    "remaining_count": remaining_count,
                    "print_status": print_status,
                    "is_completed": is_completed,
                    "printed_rate": printed_rate,
                })

            # 2. Check for Idempotency: Has this exact batch_id already been executed for this exam?
            existing_batch_qs = base_qs.filter(print_batch=batch_id)
            if existing_batch_qs.exists() and not is_reprint:
                # Already processed this batch; return current cumulative state idempotently
                total_printed = base_qs.filter(is_printed=True).count()
                remaining_count = max(0, total_registered - total_printed)
                is_completed = (total_registered > 0 and total_printed >= total_registered)
                printed_rate = round((total_printed / max(1, total_registered)) * 100, 1)
                return Response({
                    "success": True,
                    "message": f"تم استرجاع بيانات الدفعة المسجلة مسبقاً برقم ({batch_id}) بنجاح (معاملة متطابقة)",
                    "batch_id": batch_id,
                    "updated_count": existing_batch_qs.count(),
                    "batch_printed_count": existing_batch_qs.count(),
                    "total_printed_count": total_printed,
                    "total_registered_count": total_registered,
                    "remaining_count": remaining_count,
                    "print_status": "full" if is_completed else ("partial" if total_printed > 0 else "ready"),
                    "is_completed": is_completed,
                    "printed_rate": printed_rate,
                    "is_idempotent": True,
                })

            # 3. Determine target registrations to mark
            if is_reprint:
                target_qs = base_qs
            else:
                # Strictly prevent duplicate registration across batches: only select unprinted students!
                target_qs = base_qs.filter(is_printed=False)

            if isinstance(student_ids, list) and student_ids:
                # Explicit list of student IDs
                target_qs = target_qs.filter(id__in=student_ids)
            elif count is not None and str(count).isdigit() and int(count) > 0:
                # Partial count requested (e.g. 200 out of 700 remaining unprinted)
                slice_count = int(count)
                pks = list(target_qs.order_by('seatNumber', 'id').values_list('id', flat=True)[:slice_count])
                target_qs = StudentExamRegistration.objects.filter(id__in=pks)
            elif student_ids == 'all' or student_ids is None:
                # All remaining target students
                pass
            else:
                # Empty or unrecognized filter
                target_qs = target_qs.none()

            updated_count = target_qs.update(
                is_printed=True,
                printed_at=now,
                print_batch=batch_id
            )

            # 4. Cumulative counts calculated directly from persistent database records
            total_printed = base_qs.filter(is_printed=True).count()
            remaining_count = max(0, total_registered - total_printed)
            is_completed = (total_registered > 0 and total_printed >= total_registered)
            print_status = 'full' if is_completed else ('partial' if total_printed > 0 else 'ready')
            printed_rate = round((total_printed / max(1, total_registered)) * 100, 1)

            # 5. Update or create real OMRPrintOrder in database
            try:
                order_num = f"PRN-REQ-{exam.uniqueCode or exam.id}"
                ord_status = OMRPrintOrder.Status.COMPLETED if is_completed else (
                    OMRPrintOrder.Status.PRINTING if total_printed > 0 else OMRPrintOrder.Status.READY
                )
                ord_obj, _ = OMRPrintOrder.objects.get_or_create(
                    exam=exam,
                    defaults={
                        "order_number": order_num,
                        "scheduled_print_date": now.date(),
                        "status": ord_status,
                        "batch_id": batch_id,
                        "printed_at": now if is_completed else None,
                    }
                )
                ord_obj.status = ord_status
                ord_obj.batch_id = batch_id
                if is_completed:
                    ord_obj.printed_at = now
                if is_reprint:
                    ord_obj.reprinted_count = (ord_obj.reprinted_count or 0) + updated_count
                ord_obj.save()
            except Exception as e:
                pass

        return Response({
            "success": True,
            "message": f"تم توثيق طباعة {updated_count} ورقة بنجاح في الدفعة ({batch_id}). الإجمالي المطبوع: {total_printed} من {total_registered} ({printed_rate}%).",
            "batch_id": batch_id,
            "updated_count": updated_count,
            "batch_printed_count": updated_count,
            "total_printed_count": total_printed,
            "total_registered_count": total_registered,
            "remaining_count": remaining_count,
            "print_status": print_status,
            "is_completed": is_completed,
            "printed_rate": printed_rate,
        })

    @action(detail=True, methods=['get'], url_path='envelopes')
    def exam_envelopes(self, request, pk=None):
        """List official ExamPrintEnvelope records for an exam with receipt status & discrepancies."""
        exam = Exam.objects.filter(pk=pk, is_deleted=False).first()
        if not exam:
            return Response({"success": False, "message": "الاختبار غير موجود."}, status=status.HTTP_404_NOT_FOUND)
        center_id = request.query_params.get('center_id')
        search = request.query_params.get('search')
        return Response(list_exam_envelopes_payload(exam, center_id=center_id, search=search))

    @action(detail=True, methods=['post'], url_path='bulk-receive-envelopes')
    def bulk_receive_envelopes(self, request, pk=None):
        """Quickly approve physical receipt of checked envelopes for an exam/center."""
        from omr.services.envelope_bulk_receipt_service import bulk_receive_exam_envelopes

        exam = Exam.objects.filter(pk=pk, is_deleted=False).first()
        if not exam:
            return Response({"success": False, "message": "الاختبار غير موجود."}, status=status.HTTP_404_NOT_FOUND)

        data = request.data or {}
        http_code, payload = bulk_receive_exam_envelopes(
            exam=exam,
            envelope_ids=data.get('envelope_ids') or [],
            center_id=data.get('center_id'),
            confirm_all_received=bool(data.get('confirm_all_received', False)),
            notes=data.get('notes', ''),
            user=request.user,
        )
        return Response(payload, status=http_code)

    @action(detail=True, methods=['post'], url_path='receive-envelope')
    def receive_envelope(self, request, pk=None):
        """Confirm physical receipt of a returned envelope via QR/barcode and record any discrepancy."""
        exam = Exam.objects.filter(pk=pk, is_deleted=False).first()
        if not exam:
            return Response({"success": False, "message": "الاختبار غير موجود."}, status=status.HTTP_404_NOT_FOUND)

        data = request.data or {}
        try:
            received_sheets = int(data.get('received_sheets_count', 0))
            absent_count = int(data.get('absent_count', 0) or 0)
            damaged_count = int(data.get('damaged_count', 0) or 0)
        except (TypeError, ValueError):
            return Response(
                {"success": False, "code": "INVALID_COUNTS", "message": "يرجى إدخال أرقام صحيحة للأعداد المستلمة والغائبين."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        http_code, payload = receive_exam_envelope(
            exam=exam,
            envelope_code=data.get('envelope_code', ''),
            received_sheets_count=received_sheets,
            absent_count=absent_count,
            damaged_count=damaged_count,
            notes=data.get('notes', ''),
            user=request.user,
            allow_update=bool(data.get('allow_update', False)),
        )
        return Response(payload, status=http_code)

    @action(detail=True, methods=['post'], url_path='scan-envelope-image')
    def scan_envelope_image(self, request, pk=None):
        """Decode QR/barcode from an uploaded envelope label image or camera capture."""
        exam = Exam.objects.filter(pk=pk, is_deleted=False).first()
        if not exam:
            return Response({"success": False, "message": "الاختبار غير موجود."}, status=status.HTTP_404_NOT_FOUND)
        img_file = request.FILES.get('image') or request.FILES.get('file')
        if not img_file:
            return Response(
                {"success": False, "code": "IMAGE_REQUIRED", "message": "يرجى إرفاق صورة ملصق المظروف أو التقاطها بالكاميرا."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        from omr.services.envelope_barcode_decoder import decode_envelope_code_from_bytes
        decoded = decode_envelope_code_from_bytes(img_file.read())
        return Response(decoded, status=status.HTTP_200_OK if decoded.get('success') else status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'], url_path='lookup-envelope')
    def lookup_envelope(self, request):
        """Global quick lookup by envelope_code or uploaded label image/PDF to auto-fill filters."""
        from omr.services.envelope_barcode_decoder import decode_envelope_code_from_bytes
        from omr.services.envelope_lookup_service import lookup_envelope_globally

        code = str((request.data or {}).get('envelope_code') or '').strip()
        img_file = request.FILES.get('image') or request.FILES.get('file')
        if not code and img_file:
            decoded = decode_envelope_code_from_bytes(img_file.read())
            if not decoded.get('success'):
                return Response(decoded, status=status.HTTP_400_BAD_REQUEST)
            code = decoded.get('envelope_code', '')

        http_code, payload = lookup_envelope_globally(code)
        return Response(payload, status=http_code)
