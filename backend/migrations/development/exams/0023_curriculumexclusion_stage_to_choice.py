# Generated manually for safe zero-data-loss migration from SchoolStage FK to ClassPhaseChoice

from django.db import migrations, models


def _resolve_phase_from_stage_row(stage_obj):
    if stage_obj is None:
        return None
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


def forwards_copy_exclusion_stage(apps, schema_editor):
    CurriculumExclusion = apps.get_model('exams', 'CurriculumExclusion')
    SchoolStage = apps.get_model('academic', 'SchoolStage')
    stages_by_id = {s.id: s for s in SchoolStage.objects.all()}
    for exc in CurriculumExclusion.objects.filter(stage_id__isnull=False):
        stage_obj = stages_by_id.get(exc.stage_id)
        exc.stage_phase = _resolve_phase_from_stage_row(stage_obj)
        exc.save(update_fields=['stage_phase'])


def backwards_copy_exclusion_stage(apps, schema_editor):
    CurriculumExclusion = apps.get_model('exams', 'CurriculumExclusion')
    SchoolStage = apps.get_model('academic', 'SchoolStage')
    stages_by_order = {s.order: s.id for s in SchoolStage.objects.filter(is_deleted=False)}
    for exc in CurriculumExclusion.objects.filter(stage__isnull=False):
        exc.stage_id = stages_by_order.get(exc.stage)
        exc.save(update_fields=['stage'])


class Migration(migrations.Migration):

    dependencies = [
        ('academic', '0052_schoollevel_stage_to_choice'),
        ('exams', '0022_print_settings_envelopes_reprints'),
    ]

    operations = [
        migrations.AddField(
            model_name='curriculumexclusion',
            name='stage_phase',
            field=models.PositiveSmallIntegerField(
                blank=True,
                choices=[(1, 'أساسي'), (2, 'إعدادي'), (3, 'ثانوي')],
                db_index=True,
                null=True,
                verbose_name='المرحلة الدراسية',
            ),
        ),
        migrations.RunPython(forwards_copy_exclusion_stage, backwards_copy_exclusion_stage),
        migrations.RemoveField(
            model_name='curriculumexclusion',
            name='stage',
        ),
        migrations.RenameField(
            model_name='curriculumexclusion',
            old_name='stage_phase',
            new_name='stage',
        ),
    ]
