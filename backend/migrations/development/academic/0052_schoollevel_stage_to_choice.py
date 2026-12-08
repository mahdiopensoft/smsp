# Generated manually for safe zero-data-loss migration from SchoolStage FK to ClassPhaseChoice

from django.db import migrations, models


def _resolve_phase_from_stage_row(stage_obj):
    if stage_obj is None:
        return 1
    if getattr(stage_obj, 'order', None) in (1, 2, 3):
        return int(stage_obj.order)
    name = str(getattr(stage_obj, 'name_ar', '') or '').strip()
    if any(k in name for k in ('ثانوي', 'الثانوية')):
        return 3
    if any(k in name for k in ('إعدادي', 'اعدادي', 'متوسط', 'الإعدادية', 'المتوسطة')):
        return 2
    if getattr(stage_obj, 'id', None) in (1, 2, 3):
        return int(stage_obj.id)
    return 1


def forwards_copy_stage_to_phase(apps, schema_editor):
    SchoolLevel = apps.get_model('academic', 'SchoolLevel')
    SchoolStage = apps.get_model('academic', 'SchoolStage')
    stages_by_id = {s.id: s for s in SchoolStage.objects.all()}
    for lvl in SchoolLevel.objects.all():
        stage_obj = stages_by_id.get(lvl.stage_id)
        lvl.stage_phase = _resolve_phase_from_stage_row(stage_obj)
        lvl.save(update_fields=['stage_phase'])


def backwards_copy_phase_to_stage(apps, schema_editor):
    SchoolLevel = apps.get_model('academic', 'SchoolLevel')
    SchoolStage = apps.get_model('academic', 'SchoolStage')
    stages_by_order = {s.order: s.id for s in SchoolStage.objects.filter(is_deleted=False)}
    for lvl in SchoolLevel.objects.all():
        sid = stages_by_order.get(lvl.stage) or stages_by_order.get(1)
        lvl.stage_id = sid
        lvl.save(update_fields=['stage'])


class Migration(migrations.Migration):

    dependencies = [
        ('academic', '0051_examcenter_student_exam_center_examcommittee_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='schoollevel',
            name='stage_phase',
            field=models.PositiveSmallIntegerField(
                choices=[(1, 'أساسي'), (2, 'إعدادي'), (3, 'ثانوي')],
                db_index=True,
                default=1,
                verbose_name='المرحلة الدراسية',
            ),
        ),
        migrations.RunPython(forwards_copy_stage_to_phase, backwards_copy_phase_to_stage),
        migrations.RemoveField(
            model_name='schoollevel',
            name='stage',
        ),
        migrations.RenameField(
            model_name='schoollevel',
            old_name='stage_phase',
            new_name='stage',
        ),
    ]
