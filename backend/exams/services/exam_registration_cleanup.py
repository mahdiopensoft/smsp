"""High-speed, FK-safe SQL deletion of StudentExamRegistration rows for an exam."""
from __future__ import annotations

from django.db import connection

from exams.models.ExamVersion import ExamVersion
from exams.models.StudentExamRegistration import StudentExamRegistration


def fast_delete_exam_registrations(exam_id: int) -> int:
    """
    Delete all StudentExamRegistration rows belonging to `exam_id` in one SQL statement,
    bypassing Django ORM Collector's 250k+ object fetch and per-row post_delete signal loops
    while strictly honoring PROTECT (`StudentExamGrade`) and SET_NULL relations.
    """
    version_ids = list(
        ExamVersion._base_manager.filter(exam_id=exam_id).values_list("id", flat=True)
    )
    if not version_ids:
        return 0

    reg_table = StudentExamRegistration._meta.db_table
    is_pg = connection.vendor == "postgresql"
    in_clause = (
        'WHERE "examVersion_id" = ANY(%s)'
        if is_pg
        else f'WHERE "examVersion_id" IN ({",".join(["%s"] * len(version_ids))})'
    )
    params = [version_ids] if is_pg else version_ids

    with connection.cursor() as cur:
        for rel in StudentExamRegistration._meta.related_objects:
            rel_table = rel.related_model._meta.db_table
            fk_col = rel.field.column
            if rel.on_delete.__name__ == "PROTECT":
                cur.execute(
                    f'SELECT 1 FROM "{rel_table}" WHERE "{fk_col}" IN (SELECT "id" FROM "{reg_table}" {in_clause}) LIMIT 1',
                    params,
                )
                if cur.fetchone():
                    raise ValueError("لا يمكن حذف تسجيلات الطلاب لوجود درجات معتمدة مرتبطة بها.")
            elif rel.field.null:
                cur.execute(
                    f'UPDATE "{rel_table}" SET "{fk_col}" = NULL WHERE "{fk_col}" IN (SELECT "id" FROM "{reg_table}" {in_clause})',
                    params,
                )
        cur.execute(f'DELETE FROM "{reg_table}" {in_clause}', params)
        return int(cur.rowcount or 0)
