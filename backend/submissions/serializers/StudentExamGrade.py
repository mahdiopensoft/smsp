from rest_framework import serializers
from OpenSoftCoreV41.utils.classes.serializers import DynamicFieldsModelSerializer

from academic.choices.school_choices import StudentSubjectStatusChoice
from submissions.models.GradeDispatchBatch import GradeDispatchBatch
from submissions.models.StudentExamGrade import StudentExamGrade
from submissions.models.StudentGradeAdjustmentLog import StudentGradeAdjustmentLog


def _user_display(user) -> str:
    if not user:
        return ''
    full = f"{getattr(user, 'first_name', '') or ''} {getattr(user, 'last_name', '') or ''}".strip()
    return full or getattr(user, 'username', '') or str(user)


class StudentExamGradeSerializer(DynamicFieldsModelSerializer):
    student_name = serializers.SerializerMethodField(read_only=True)
    academic_number = serializers.SerializerMethodField(read_only=True)
    exam_title = serializers.CharField(source='exam.title', read_only=True)
    exam_code = serializers.CharField(source='exam.uniqueCode', read_only=True)
    subject_name = serializers.SerializerMethodField(read_only=True)
    class_track_name = serializers.SerializerMethodField(read_only=True)
    academic_year_name = serializers.SerializerMethodField(read_only=True)
    exam_center_name = serializers.SerializerMethodField(read_only=True)
    distribution_plan_name = serializers.SerializerMethodField(read_only=True)
    marks_system_name = serializers.SerializerMethodField(read_only=True)
    subject_status_display = serializers.CharField(source='get_subject_status_display', read_only=True)
    lifecycle_status_display = serializers.CharField(source='get_lifecycle_status_display', read_only=True)
    receipt_code = serializers.SerializerMethodField(read_only=True)
    posted_by_name = serializers.SerializerMethodField(read_only=True)
    approved_by_name = serializers.SerializerMethodField(read_only=True)
    adjustments_count = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = StudentExamGrade
        fields = [
            'id', 'exam', 'exam_title', 'exam_code', 'academic_year', 'academic_year_name',
            'student', 'student_name', 'academic_number', 'registration', 'submission',
            'class_subject', 'subject_name', 'class_track_name',
            'distribution_plan', 'distribution_plan_name', 'marks_system_name',
            'exam_center', 'exam_center_name', 'seat_number', 'secret_number',
            'raw_mcq_score', 'raw_essay_score', 'raw_total_score', 'raw_max_score',
            'final_grade', 'component_max_grade', 'component_fail_grade',
            'subject_status', 'subject_status_display', 'is_pass',
            'lifecycle_status', 'lifecycle_status_display', 'is_locked',
            'dispatch_batch', 'receipt_code', 'integrity_hash',
            'posted_by', 'posted_by_name', 'posted_at',
            'approved_by', 'approved_by_name', 'approved_at',
            'adjustments_count', 'created_at',
        ]
        read_only_fields = fields

    def get_student_name(self, obj):
        if obj.student_id and obj.student:
            return obj.student.name_ar or obj.student.name_en or '—'
        return '—'

    def get_academic_number(self, obj):
        if obj.student_id and obj.student:
            return obj.student.academic_number or ''
        return ''

    def get_subject_name(self, obj):
        if obj.exam_id and obj.exam:
            return obj.exam.resolved_subject_name or '—'
        return '—'

    def get_class_track_name(self, obj):
        if obj.class_subject_id and obj.class_subject and obj.class_subject.class_track:
            return str(obj.class_subject.class_track)
        if obj.exam_id and obj.exam and obj.exam.class_track:
            return str(obj.exam.class_track)
        return '—'

    def get_academic_year_name(self, obj):
        if obj.academic_year_id and obj.academic_year:
            return str(obj.academic_year)
        return '—'

    def get_exam_center_name(self, obj):
        if obj.exam_center_id and obj.exam_center:
            return obj.exam_center.name_ar
        return '—'

    def get_distribution_plan_name(self, obj):
        if obj.distribution_plan_id and obj.distribution_plan and obj.distribution_plan.fk_type_of_grade:
            return obj.distribution_plan.fk_type_of_grade.name_ar
        return '—'

    def get_marks_system_name(self, obj):
        if obj.distribution_plan_id and obj.distribution_plan and obj.distribution_plan.fk_marks_system:
            return obj.distribution_plan.fk_marks_system.name
        return '—'

    def get_receipt_code(self, obj):
        if obj.dispatch_batch_id and obj.dispatch_batch:
            return obj.dispatch_batch.receipt_code
        return ''

    def get_posted_by_name(self, obj):
        return _user_display(obj.posted_by)

    def get_approved_by_name(self, obj):
        return _user_display(obj.approved_by)

    def get_adjustments_count(self, obj):
        return getattr(obj, '_adjustments_count', 0)


class GradeDispatchBatchSerializer(DynamicFieldsModelSerializer):
    exam_title = serializers.CharField(source='exam.title', read_only=True)
    exam_code = serializers.CharField(source='exam.uniqueCode', read_only=True)
    subject_name = serializers.SerializerMethodField(read_only=True)
    distribution_plan_name = serializers.SerializerMethodField(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    target_system_display = serializers.CharField(source='get_target_system_display', read_only=True)
    dispatched_by_name = serializers.SerializerMethodField(read_only=True)
    rolled_back_by_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = GradeDispatchBatch
        fields = [
            'id', 'receipt_code', 'exam', 'exam_title', 'exam_code', 'subject_name',
            'distribution_plan', 'distribution_plan_name', 'target_system', 'target_system_display',
            'status', 'status_display', 'students_count', 'present_count', 'absent_count',
            'batch_checksum', 'dispatched_by', 'dispatched_by_name', 'dispatched_at',
            'rolled_back_by', 'rolled_back_by_name', 'rolled_back_at', 'rollback_reason',
            'notes', 'created_at',
        ]
        read_only_fields = fields

    def get_subject_name(self, obj):
        return obj.exam.resolved_subject_name if (obj.exam_id and obj.exam) else '—'

    def get_distribution_plan_name(self, obj):
        if obj.distribution_plan_id and obj.distribution_plan and obj.distribution_plan.fk_type_of_grade:
            return obj.distribution_plan.fk_type_of_grade.name_ar
        return '—'

    def get_dispatched_by_name(self, obj):
        return _user_display(obj.dispatched_by)

    def get_rolled_back_by_name(self, obj):
        return _user_display(obj.rolled_back_by)


class StudentGradeAdjustmentLogSerializer(DynamicFieldsModelSerializer):
    seat_number = serializers.CharField(source='student_grade.seat_number', read_only=True)
    secret_number = serializers.CharField(source='student_grade.secret_number', read_only=True)
    student_name = serializers.SerializerMethodField(read_only=True)
    exam_id = serializers.IntegerField(source='student_grade.exam_id', read_only=True)
    exam_title = serializers.CharField(source='student_grade.exam.title', read_only=True)
    subject_name = serializers.SerializerMethodField(read_only=True)
    adjustment_type_display = serializers.CharField(source='get_adjustment_type_display', read_only=True)
    old_status_display = serializers.SerializerMethodField(read_only=True)
    new_status_display = serializers.SerializerMethodField(read_only=True)
    changed_by_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = StudentGradeAdjustmentLog
        fields = [
            'id', 'student_grade', 'seat_number', 'secret_number', 'student_name',
            'exam_id', 'exam_title', 'subject_name',
            'adjustment_type', 'adjustment_type_display',
            'old_grade', 'new_grade', 'old_status', 'old_status_display',
            'new_status', 'new_status_display', 'decree_reference', 'reason',
            'needs_redispatch', 'changed_by', 'changed_by_name', 'created_at',
        ]
        read_only_fields = fields

    def get_student_name(self, obj):
        sg = obj.student_grade
        return sg.student.name_ar if (sg and sg.student_id and sg.student) else '—'

    def get_subject_name(self, obj):
        sg = obj.student_grade
        return sg.exam.resolved_subject_name if (sg and sg.exam_id and sg.exam) else '—'

    def get_old_status_display(self, obj):
        return dict(StudentSubjectStatusChoice.choices).get(obj.old_status, str(obj.old_status))

    def get_new_status_display(self, obj):
        return dict(StudentSubjectStatusChoice.choices).get(obj.new_status, str(obj.new_status))

    def get_changed_by_name(self, obj):
        return _user_display(obj.changed_by)
