# Generated manually after detaching all ForeignKeys from SchoolStage

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('academic', '0052_schoollevel_stage_to_choice'),
        ('exams', '0023_curriculumexclusion_stage_to_choice'),
    ]

    operations = [
        migrations.DeleteModel(
            name='SchoolStage',
        ),
    ]
