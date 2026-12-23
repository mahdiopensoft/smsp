from django.db import transaction
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response

from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from bank.models.Answer import Answer
from bank.models.AuditLog import AuditLog
from bank.models.ImportSession import ImportSession
from bank.models.Question import Question
from bank.models.QuestionMetrics import QuestionMetrics
from bank.serializers.Question import QuestionSerializer
from bank.services.question_import_curriculum import resolve_curriculum_batch
from bank.services.question_import_parser import (
    determine_question_type,
    extract_rows_from_excel,
    parse_bloom,
    parse_difficulty,
    parse_mark,
    parse_multiple_correct_indices,
    parse_questions_payload,
    parse_single_correct_index,
    parse_time,
    parse_true_false_val,
)


def _lesson_exists(institution_type: str, lesson_pk: int) -> bool:
    if institution_type == "school":
        from academic.models.schools.SchoolLesson import SchoolLesson
        return SchoolLesson.objects.filter(id=lesson_pk, is_deleted=False).exists()
    if institution_type == "institute":
        from academic.models.institutes.InstituteLesson import InstituteLesson
        return InstituteLesson.objects.filter(id=lesson_pk, is_deleted=False).exists()
    from academic.models.universities.UniversityLesson import UniversityLesson
    return UniversityLesson.objects.filter(id=lesson_pk, is_deleted=False).exists()


def _build_answers_for_question(q, q_type, is_true_field, raw_correct, options):
    answers = []
    used_orders = set()

    if q_type == Question.TypeChoices.SINGLE_CHOICE:
        correct_idx = parse_single_correct_index(raw_correct, options)
        for opt_num, opt_val in options:
            order_val = opt_num
            while order_val in used_orders:
                order_val += 1
            used_orders.add(order_val)
            answers.append(Answer(question=q, text=opt_val, isTrue=(opt_num == correct_idx), order_index=order_val))
    elif q_type == Question.TypeChoices.MULTIPLE_CHOICE:
        correct_indices = parse_multiple_correct_indices(raw_correct, options)
        for opt_num, opt_val in options:
            order_val = opt_num
            while order_val in used_orders:
                order_val += 1
            used_orders.add(order_val)
            answers.append(Answer(question=q, text=opt_val, isTrue=(opt_num in correct_indices), order_index=order_val))
    elif q_type == Question.TypeChoices.TRUE_FALSE:
        truth_val = is_true_field is True
        if len(options) >= 2:
            for opt_num, opt_val in options[:2]:
                is_correct = truth_val if opt_num == 1 else (not truth_val)
                answers.append(Answer(question=q, text=opt_val, isTrue=is_correct, order_index=opt_num))
        else:
            answers.append(Answer(question=q, text="صح", isTrue=truth_val, order_index=1))
            answers.append(Answer(question=q, text="خطأ", isTrue=not truth_val, order_index=2))
    return answers


class QuestionImportMVS(AllMVS):
    """
    Dedicated ModelViewSet for Excel/CSV Question Importing.
    Endpoint: /api/bank/question-import/
    Supports hybrid single-lesson fallback and per-row Unit/Lesson/Objective validation.
    """

    queryset = Question.objects.all()
    serializer_class = QuestionSerializer

    def create(self, request, *args, **kwargs):
        return self._process_excel_import(request)

    @action(detail=False, methods=["post"], url_path="import-excel")
    def import_excel(self, request):
        return self._process_excel_import(request)

    @action(detail=False, methods=["post"], url_path="validate-curriculum")
    def validate_curriculum(self, request):
        req_data = getattr(request, "data", {}) or {}
        institution_type = (req_data.get("institution_type") or "school").strip().lower()
        raw_subject = req_data.get("subject_id") or req_data.get("subject")
        raw_lesson = req_data.get("fk_lesson") or req_data.get("lesson")
        subject_id = int(raw_subject) if str(raw_subject or "").isdigit() else None
        default_lesson_id = int(raw_lesson) if str(raw_lesson or "").isdigit() else None
        rows = req_data.get("rows") or []
        if not isinstance(rows, list):
            return Response({"success": False, "message": "صيغة الصفوف غير صالحة."}, status=status.HTTP_400_BAD_REQUEST)
        results, errors = resolve_curriculum_batch(
            rows=rows,
            institution_type=institution_type,
            subject_id=subject_id,
            default_lesson_id=default_lesson_id,
        )
        return Response({
            "success": True,
            "results": results,
            "errors": errors,
            "valid": len(errors) == 0,
        })

    def _process_excel_import(self, request):
        req_data = getattr(request, "data", None)
        if req_data is None:
            req_data = getattr(request, "POST", {})
        req_files = getattr(request, "FILES", {})

        lesson_id = req_data.get("fk_lesson") or req_data.get("lesson")
        subject_id_raw = req_data.get("subject_id") or req_data.get("subject")
        subject_pk = int(subject_id_raw) if str(subject_id_raw or "").isdigit() else None
        file_obj = req_files.get("file") or req_data.get("file")
        questions_raw = req_data.get("questions")

        if not file_obj and not questions_raw:
            return Response(
                {"success": False, "message": "يجب توفير ملف الإكسل أو قائمة الأسئلة المجهزة"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        created_by = request.user if request.user and request.user.is_authenticated else None
        user_display_name = "مستخدم النظام"
        if created_by:
            user_display_name = f"{created_by.first_name or ''} {created_by.last_name or ''}".strip() or created_by.username
        file_name = getattr(file_obj, "name", "قائمة أسئلة جاهزة")
        institution_type = (req_data.get("institution_type") or "school").strip().lower()

        default_lesson_pk = None
        if lesson_id not in (None, "", "null", "undefined"):
            try:
                default_lesson_pk = int(lesson_id)
            except (ValueError, TypeError):
                return Response(
                    {"success": False, "message": "معرّف الدرس المحدد غير صالح."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if not _lesson_exists(institution_type, default_lesson_pk):
                return Response(
                    {"success": False, "message": "الدرس المحدد غير موجود."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        try:
            if questions_raw:
                standardized_rows = parse_questions_payload(questions_raw)
            else:
                standardized_rows = extract_rows_from_excel(file_obj)
                if standardized_rows is None:
                    return Response(
                        {"success": False, "message": "ملف الإكسل فارغ ولا يحتوي على بيانات"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            if not standardized_rows:
                return Response(
                    {"success": False, "message": "لا توجد أسئلة صالحة للاستيراد"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            resolved_curriculum, curriculum_errors = resolve_curriculum_batch(
                rows=standardized_rows,
                institution_type=institution_type,
                subject_id=subject_pk,
                default_lesson_id=default_lesson_pk,
            )
            if curriculum_errors:
                first_msg = curriculum_errors[0]["message"]
                return Response(
                    {
                        "success": False,
                        "message": f"تعذر الاستيراد لوجود ({len(curriculum_errors)}) خطأ في ربط الوحدة/الدرس: {first_msg}",
                        "curriculum_errors": curriculum_errors,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            type_counts = {
                Question.TypeChoices.SINGLE_CHOICE: 0,
                Question.TypeChoices.MULTIPLE_CHOICE: 0,
                Question.TypeChoices.TRUE_FALSE: 0,
                Question.TypeChoices.ESSAY: 0,
            }
            lesson_breakdown = {}
            all_answers_to_create = []
            created_questions = []

            with transaction.atomic():
                import_session = ImportSession.objects.create()

                for row_idx, row_data in enumerate(standardized_rows):
                    curr = resolved_curriculum[row_idx]
                    row_fk_kwargs = {"lesson_id": None, "school_lesson_id": None, "institute_lesson_id": None}
                    if institution_type == "school":
                        row_fk_kwargs["school_lesson_id"] = curr["lesson_id"]
                    elif institution_type == "institute":
                        row_fk_kwargs["institute_lesson_id"] = curr["lesson_id"]
                    else:
                        row_fk_kwargs["lesson_id"] = curr["lesson_id"]
                    l_label = curr.get("lesson_name") or str(curr.get("lesson_id"))
                    lesson_breakdown[l_label] = lesson_breakdown.get(l_label, 0) + 1

                    options = row_data["options"]
                    raw_correct = row_data["raw_correct"]
                    q_type = determine_question_type(row_data["raw_type"], raw_correct, options)
                    q_mark = parse_mark(row_data.get("mark"), 1.0)
                    q_difficulty = parse_difficulty(row_data.get("difficulty", "2"))
                    q_bloom = parse_bloom(row_data.get("bloom", "تطبيق"))
                    q_time = parse_time(row_data.get("time", 1))

                    is_true_field = None
                    answer_text_field = None
                    if q_type == Question.TypeChoices.TRUE_FALSE:
                        truth_val = parse_true_false_val(raw_correct)
                        is_true_field = truth_val
                        answer_text_field = "صح" if truth_val else "خطأ"
                    elif q_type == Question.TypeChoices.ESSAY:
                        answer_text_field = raw_correct

                    q = Question.objects.create(
                        content=row_data["text"],
                        questionType=q_type,
                        difficulty=q_difficulty,
                        bloomLevel=q_bloom,
                        defaultMark=q_mark,
                        expected_time_minutes=q_time,
                        status=Question.StatusChoices.PENDING,
                        institution_type=institution_type,
                        **row_fk_kwargs,
                        createdBy=created_by,
                        import_session=import_session,
                        isTrue=is_true_field,
                        answerText=answer_text_field,
                    )
                    if institution_type == "school" and curr.get("objective_id"):
                        q.school_objectives.add(curr["objective_id"])

                    created_questions.append(q)
                    type_counts[q_type] = type_counts.get(q_type, 0) + 1
                    all_answers_to_create.extend(
                        _build_answers_for_question(q, q_type, is_true_field, raw_correct, options)
                    )

                if all_answers_to_create:
                    Answer.objects.bulk_create(all_answers_to_create)

                if created_questions:
                    QuestionMetrics.objects.bulk_create([QuestionMetrics(question=q) for q in created_questions])
                    AuditLog.objects.bulk_create([
                        AuditLog(
                            user=created_by,
                            action=AuditLog.ActionChoices.IMPORT,
                            resource_type="Question",
                            resource_id=str(q.id),
                            description=f"تم استيراد سؤال ({q.questionType}) من ملف إكسل ({file_name}) بواسطة {user_display_name}",
                            changes={
                                "source": "excel",
                                "file_name": file_name,
                                "type": q.questionType,
                                "mark": q.defaultMark,
                                "difficulty": q.difficulty,
                            },
                        )
                        for q in created_questions
                    ])

            created_count = len(created_questions)
            return Response(
                {
                    "success": True,
                    "count": created_count,
                    "type_breakdown": type_counts,
                    "lesson_breakdown": lesson_breakdown,
                    "import_session_id": str(import_session.id) if created_questions else None,
                    "message": f"تم استيراد {created_count} أسئلة بنجاح إلى ({len(lesson_breakdown)}) درس!",
                },
                status=status.HTTP_201_CREATED,
            )
        except Exception as e:
            return Response(
                {"success": False, "message": f"فشل في استيراد الملف: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
