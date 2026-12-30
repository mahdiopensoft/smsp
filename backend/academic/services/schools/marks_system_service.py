from io import BytesIO
from django.db import transaction
from django.db.models import Q
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from rest_framework import serializers as drf_serializers

from academic.choices.school_choices import GradeCategoryChoice
from academic.models.schools.SchoolTypeOfGrade import SchoolTypeOfGrade
from academic.models.schools.SchoolMarksSystem import SchoolMarksSystem
from academic.models.schools.SchoolMarksDistributionPlan import SchoolMarksDistributionPlan
from academic.validators import (
    validate_arabic_text,
    validate_code_format,
    validate_english_text,
    validate_note_length,
    validate_numeric_order_str,
    validate_strict_int,
    validate_uploaded_file,
)


class MarksDistributionValidationError(Exception):
    """Structured domain validation error for school marks distribution."""

    def __init__(self, message, details=None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


def _fmt_err(exc) -> str:
    detail = getattr(exc, 'detail', exc)
    if isinstance(detail, list):
        return ' '.join(str(x) for x in detail)
    if isinstance(detail, dict):
        return ' '.join(str(v[0] if isinstance(v, list) else v) for v in detail.values())
    return str(detail)


def _parse_int(val, field_label, allow_zero=False):
    try:
        return validate_strict_int(
            val,
            label=field_label,
            min_value=0 if allow_zero else 1,
            max_value=500,
            allow_null=False,
        )
    except drf_serializers.ValidationError as exc:
        raise MarksDistributionValidationError(_fmt_err(exc))


@transaction.atomic
def save_distribution_plans(marks_system: SchoolMarksSystem, type_of_grade_list: list):
    """Atomically validate and replace/update distribution plans for a SchoolMarksSystem."""
    if not isinstance(type_of_grade_list, list) or len(type_of_grade_list) == 0:
        raise MarksDistributionValidationError("يرجى إضافة بند توزيع واحد على الأقل قبل الحفظ.")

    expected_count = int(marks_system.num_number or 1)
    if len(type_of_grade_list) != expected_count:
        raise MarksDistributionValidationError(
            f"عدد بنود التوزيع يجب أن يساوي ({expected_count}) كما هو محدد في النظام، والعدد الحالي ({len(type_of_grade_list)})."
        )

    normalized_rows = []
    seen_type_ids = set()
    seen_codes = set()
    total_grade = 0
    total_fail_grade = 0

    for idx, raw in enumerate(type_of_grade_list, start=1):
        if not isinstance(raw, dict):
            raise MarksDistributionValidationError(f"تنسيق الصف رقم ({idx}) غير صالح.")

        raw_type = raw.get('fk_type_of_grade')
        type_id = raw_type.get('id') if isinstance(raw_type, dict) else raw_type
        if not type_id or not str(type_id).strip().isdigit():
            raise MarksDistributionValidationError(f"يرجى اختيار نوع الدرجة في الصف رقم ({idx}).")
        type_id = int(str(type_id).strip())

        if type_id in seen_type_ids:
            raise MarksDistributionValidationError(f"لا يمكن تكرار نفس نوع الدرجة في أكثر من صف (الصف رقم {idx}).")
        seen_type_ids.add(type_id)

        grade = _parse_int(raw.get('grade'), f"الدرجة الكبرى في الصف ({idx})", allow_zero=False)
        raw_fail = raw.get('fail_grade', 0)
        fail_grade = 0 if raw_fail in (None, '') else _parse_int(raw_fail, f"الدرجة الصغرى في الصف ({idx})", allow_zero=True)

        if fail_grade > grade:
            raise MarksDistributionValidationError(
                f"الدرجة الصغرى ({fail_grade}) لا يمكن أن تتجاوز الدرجة الكبرى ({grade}) في الصف رقم ({idx})."
            )

        try:
            code = validate_code_format(raw.get('code'), label=f"رمز البند في الصف ({idx})", required=False, max_length=20)
        except drf_serializers.ValidationError as exc:
            raise MarksDistributionValidationError(_fmt_err(exc))
        if code:
            code_key = code.lower()
            if code_key in seen_codes:
                raise MarksDistributionValidationError(f"رمز البند ({code}) مكرر داخل نفس النظام.")
            seen_codes.add(code_key)

        raw_order = raw.get('order')
        if raw_order in (None, ''):
            order = str(idx)
        else:
            try:
                order = validate_numeric_order_str(raw_order, label=f"الترتيب في الصف ({idx})", min_value=0, max_value=9999) or str(idx)
            except drf_serializers.ValidationError as exc:
                raise MarksDistributionValidationError(_fmt_err(exc))
        raw_id = raw.get('id')
        plan_id = int(raw_id) if (isinstance(raw_id, int) or (isinstance(raw_id, str) and raw_id.isdigit())) else None

        total_grade += grade
        total_fail_grade += fail_grade
        normalized_rows.append({
            'id': plan_id,
            'fk_type_of_grade_id': type_id,
            'grade': grade,
            'fail_grade': fail_grade,
            'code': code,
            'order': order,
        })

    valid_type_ids = set(
        SchoolTypeOfGrade.objects.filter(id__in=seen_type_ids, is_deleted=False).values_list('id', flat=True)
    )
    missing_types = seen_type_ids - valid_type_ids
    if missing_types:
        raise MarksDistributionValidationError("أحد أنواع الدرجات المحددة غير موجود أو محذوف.")

    if total_grade != int(marks_system.max_grade):
        raise MarksDistributionValidationError(
            f"مجموع الدرجات الكبرى ({total_grade}) يجب أن يساوي النهاية العظمى للنظام ({marks_system.max_grade})."
        )

    target_min = int(marks_system.min_grade or 0)
    if target_min == 0 and total_fail_grade != 0:
        raise MarksDistributionValidationError(
            "النهاية الصغرى للنظام تساوي 0؛ يجب أن تكون الدرجة الصغرى لجميع البنود صفراً."
        )
    if target_min > 0 and total_fail_grade != target_min:
        raise MarksDistributionValidationError(
            f"مجموع الدرجات الصغرى ({total_fail_grade}) يجب أن يساوي النهاية الصغرى للنظام ({target_min})."
        )

    existing_qs = SchoolMarksDistributionPlan.objects.filter(fk_marks_system=marks_system, is_deleted=False)
    existing_by_id = {p.id: p for p in existing_qs}
    existing_by_type = {p.fk_type_of_grade_id: p for p in existing_qs}

    kept_ids = []
    # Soft-delete removed rows first to avoid unique-constraint clashes on (fk_marks_system, fk_type_of_grade/code)
    incoming_type_ids = {r['fk_type_of_grade_id'] for r in normalized_rows}
    existing_qs.exclude(fk_type_of_grade_id__in=incoming_type_ids).update(is_deleted=True)

    # Temporarily clear codes on remaining rows so swaps never collide with the unique code index
    existing_qs.filter(fk_type_of_grade_id__in=incoming_type_ids).update(code=None)

    saved_plans = []
    for row in normalized_rows:
        target = existing_by_id.get(row['id']) if row['id'] else None
        if target is None or target.fk_type_of_grade_id != row['fk_type_of_grade_id']:
            target = existing_by_type.get(row['fk_type_of_grade_id'])

        if target is not None:
            target.grade = row['grade']
            target.fail_grade = row['fail_grade']
            target.code = row['code']
            target.order = row['order']
            target.is_deleted = False
            target.full_clean()
            target.save()
            saved_plans.append(target)
            kept_ids.append(target.id)
        else:
            plan = SchoolMarksDistributionPlan(
                fk_marks_system=marks_system,
                fk_type_of_grade_id=row['fk_type_of_grade_id'],
                grade=row['grade'],
                fail_grade=row['fail_grade'],
                code=row['code'],
                order=row['order'],
            )
            plan.full_clean()
            plan.save()
            saved_plans.append(plan)
            kept_ids.append(plan.id)

    SchoolMarksDistributionPlan.objects.filter(
        fk_marks_system=marks_system, is_deleted=False
    ).exclude(id__in=kept_ids).update(is_deleted=True)

    return saved_plans


_CATEGORY_MAP = {
    '1': GradeCategoryChoice.COLLECTOR,
    'collector': GradeCategoryChoice.COLLECTOR,
    'محصلة': GradeCategoryChoice.COLLECTOR,
    'أعمال سنة': GradeCategoryChoice.COLLECTOR,
    'محصلة أعمال سنة': GradeCategoryChoice.COLLECTOR,
    '2': GradeCategoryChoice.FINAL_EXAM,
    'final': GradeCategoryChoice.FINAL_EXAM,
    'final_exam': GradeCategoryChoice.FINAL_EXAM,
    'امتحان نهائي': GradeCategoryChoice.FINAL_EXAM,
    'نهائي': GradeCategoryChoice.FINAL_EXAM,
    '3': GradeCategoryChoice.ADDITIONAL,
    'additional': GradeCategoryChoice.ADDITIONAL,
    'أنشطة': GradeCategoryChoice.ADDITIONAL,
    'أنشطة / أخرى': GradeCategoryChoice.ADDITIONAL,
}


def _normalize_category(raw_val):
    if raw_val in (None, ''):
        return GradeCategoryChoice.FINAL_EXAM
    key = str(raw_val).strip().lower()
    if key in _CATEGORY_MAP:
        return int(_CATEGORY_MAP[key])
    try:
        fval = float(key)
        if fval.is_integer() and int(fval) in GradeCategoryChoice.values:
            return int(fval)
    except (TypeError, ValueError):
        pass
    raise MarksDistributionValidationError(
        f"قيمة التصنيف ({raw_val}) غير صالحة؛ القيم المسموحة: 1 (محصلة أعمال سنة)، 2 (امتحان نهائي)، 3 (أنشطة)."
    )


def _resolve_header_map(raw_headers):
    aliases = {
        'code': {'exam_type_id', 'code', 'رمز البند', 'كود نوع الدرجة', 'الرمز', 'الكود'},
        'name_ar': {'exam_type_name', 'name_ar', 'اسم البند (عربي)', 'اسم نوع الدرجة (عربي)', 'الاسم بالعربي', 'الاسم'},
        'name_en': {'exam_type_namex', 'name_en', 'اسم البند (إنجليزي)', 'اسم نوع الدرجة (إنجليزي)', 'الاسم بالإنجليزي'},
        'category': {'category', 'تصنيف البند', 'التصنيف'},
        'order': {'order', 'ترتيب البند', 'الترتيب'},
        'description': {'description', 'الوصف', 'ملاحظات'},
    }
    col_idx = {}
    for i, h in enumerate(raw_headers):
        norm = str(h or '').strip().lower()
        for target_field, names in aliases.items():
            if norm in names and target_field not in col_idx:
                col_idx[target_field] = i
    return col_idx


def import_type_of_grades_from_excel(excel_file):
    """Import or update SchoolTypeOfGrade rows from an uploaded .xlsx file."""
    if not excel_file:
        raise MarksDistributionValidationError("يرجى إرفاق ملف Excel أولاً.")
    try:
        validate_uploaded_file(excel_file, label="ملف الاستيراد", max_mb=5, allowed_exts=('.xlsx',))
    except drf_serializers.ValidationError as exc:
        raise MarksDistributionValidationError(_fmt_err(exc))
    filename = str(getattr(excel_file, 'name', '') or '').lower()
    if not filename.endswith('.xlsx'):
        raise MarksDistributionValidationError("الملف يجب أن يكون بصيغة Excel (.xlsx).")

    try:
        wb = openpyxl.load_workbook(excel_file, data_only=True)
    except Exception as exc:
        raise MarksDistributionValidationError(f"تعذر قراءة ملف Excel: {exc}")

    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        raise MarksDistributionValidationError("ملف Excel لا يحتوي على بيانات للاستيراد.")

    col_idx = _resolve_header_map(rows[0])
    missing = [lbl for f, lbl in [('code', 'exam_type_id / الرمز'), ('name_ar', 'exam_type_name / الاسم بالعربي')] if f not in col_idx]
    if missing:
        raise MarksDistributionValidationError(f"ملف الإكسل ينقصه الأعمدة الإلزامية: {', '.join(missing)}")

    created_count = 0
    updated_count = 0
    errors = []
    total_processed = 0

    for row_num, row in enumerate(rows[1:], start=2):
        if not any(cell is not None and str(cell).strip() != '' for cell in row):
            continue
        total_processed += 1

        def _cell(field_name):
            idx = col_idx.get(field_name)
            if idx is None or idx >= len(row):
                return ''
            val = row[idx]
            if val is None:
                return ''
            if isinstance(val, float) and val.is_integer():
                return str(int(val))
            return str(val).strip()

        raw_code = _cell('code')
        raw_name_ar = _cell('name_ar')
        raw_name_en = _cell('name_en') or None
        raw_category = _cell('category')
        raw_order = _cell('order') or None
        raw_description = _cell('description') or None

        try:
            name_ar = validate_arabic_text(raw_name_ar, label="اسم نوع الدرجة (عربي)", required=True)
            code = validate_code_format(raw_code, label="رمز/كود نوع الدرجة", required=True, max_length=20)
            name_en = validate_english_text(raw_name_en, label="الاسم بالإنجليزي", required=False)
            category = _normalize_category(raw_category)
            order = validate_numeric_order_str(raw_order, label="الترتيب", min_value=0, max_value=9999) if raw_order else None
            description = validate_note_length(raw_description, label="الوصف", max_length=250)
        except (drf_serializers.ValidationError, MarksDistributionValidationError) as exc:
            err_msg = exc.message if isinstance(exc, MarksDistributionValidationError) else _fmt_err(exc)
            errors.append({'row': row_num, 'code': raw_code, 'name_ar': raw_name_ar, 'error': err_msg})
            continue

        try:
            existing = SchoolTypeOfGrade.objects.filter(is_deleted=False).filter(
                Q(code__iexact=code) | Q(name_ar__iexact=name_ar)
            ).first()
            if existing:
                existing.name_ar = name_ar
                existing.name_en = name_en
                existing.code = code
                existing.category = category
                if order is not None:
                    existing.order = order
                if description is not None:
                    existing.description = description
                existing.full_clean()
                existing.save()
                updated_count += 1
            else:
                obj = SchoolTypeOfGrade(
                    code=code,
                    name_ar=name_ar,
                    name_en=name_en,
                    category=category,
                    order=order,
                    description=description,
                )
                obj.full_clean()
                obj.save()
                created_count += 1
        except Exception as exc:
            errors.append({'row': row_num, 'code': code, 'name_ar': name_ar, 'error': str(exc)})

    return {
        'total_processed': total_processed,
        'successful_count': created_count + updated_count,
        'created_count': created_count,
        'updated_count': updated_count,
        'errors_count': len(errors),
        'errors': errors,
    }


def build_type_of_grades_template_xlsx() -> bytes:
    """Build a downloadable .xlsx template matching Control + SMSP columns."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "أنواع_الدرجات"
    ws.sheet_view.rightToLeft = True

    headers = ['exam_type_id', 'exam_type_name', 'exam_type_namex', 'category', 'order', 'description']
    ws.append(headers)
    header_fill = PatternFill(start_color='1363DF', end_color='1363DF', fill_type='solid')
    header_font = Font(bold=True, color='FFFFFF')
    for col_num in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_num)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center', vertical='center')

    samples = [
        ['1', 'محصلة أعمال السنة', 'Year Work', '1', '1', 'درجات أعمال السنة والمواظبة'],
        ['2', 'الامتحان النهائي (تحريري)', 'Final Exam', '2', '2', 'درجة الاختبار الوزاري أو النهائي'],
        ['3', 'الاختبار العملي / الشفوي', 'Practical / Oral', '3', '3', 'درجة الأنشطة والتقييم العملي'],
    ]
    for s in samples:
        ws.append(s)

    for col_letter, width in [('A', 16), ('B', 28), ('C', 24), ('D', 14), ('E', 12), ('F', 34)]:
        ws.column_dimensions[col_letter].width = width

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
