from academic.models.common.AcademicYear import AcademicYear


def sync_student_current_context(student_id: int):
    """
    Synchronize quick-reference fields on `Student` (`exam_center`, `organization`,
    `class_track`, `registration_date`) from the student's active current-year
    (or latest) `StudentEnrollment` and `StudentSeatAssignment`.
    """
    from academic.models.common.Student import Student
    from academic.models.schools.StudentEnrollment import StudentEnrollment
    from academic.models.schools.StudentSeatAssignment import StudentSeatAssignment

    student = Student.objects.filter(id=student_id, is_deleted=False).first()
    if not student:
        return

    current_year = AcademicYear.objects.filter(is_current=True, is_deleted=False).first()

    # 1. Resolve active enrollment (prefer current academic year, then most recent)
    enr_qs = StudentEnrollment.objects.filter(student_id=student_id, is_deleted=False)
    enrollment = None
    if current_year:
        enrollment = enr_qs.filter(academic_year_id=current_year.id).order_by('-id').first()
    if not enrollment:
        enrollment = enr_qs.order_by('-academic_year_id', '-id').first()

    # 2. Resolve active seat assignment (prefer current academic year, first non-withheld or latest round)
    seat_qs = StudentSeatAssignment.objects.filter(student_id=student_id, is_deleted=False, exam_center__isnull=False)
    seat = None
    if current_year:
        seat = seat_qs.filter(academic_year_id=current_year.id).order_by('is_retake', '-exam_round', '-id').first()
    if not seat:
        seat = seat_qs.order_by('-academic_year_id', 'is_retake', '-exam_round', '-id').first()

    # If enrollment exists without direct seat center, fallback to SchoolCenterDistribution for that school & year
    resolved_center_id = seat.exam_center_id if seat else None
    if not resolved_center_id and enrollment:
        from academic.models.schools.SchoolCenterDistribution import SchoolCenterDistribution
        dist = SchoolCenterDistribution.objects.filter(
            organization_id=enrollment.organization_id,
            academic_year_id=enrollment.academic_year_id,
            is_deleted=False,
        ).order_by('-id').first()
        if dist:
            resolved_center_id = dist.exam_center_id

    updates = []
    if resolved_center_id is not None and student.exam_center_id != resolved_center_id:
        student.exam_center_id = resolved_center_id
        updates.append('exam_center')
    elif resolved_center_id is None and seat_qs.count() == 0 and student.exam_center_id is not None:
        # Clear exam_center only if all seat assignments were removed/deleted
        has_any_seat = StudentSeatAssignment.objects.filter(student_id=student_id, is_deleted=False).exists()
        if not has_any_seat:
            student.exam_center_id = None
            updates.append('exam_center')

    if enrollment:
        if enrollment.organization_id and student.organization_id != enrollment.organization_id:
            student.organization_id = enrollment.organization_id
            updates.append('organization')
        if enrollment.class_track_id and student.class_track_id != enrollment.class_track_id:
            student.class_track_id = enrollment.class_track_id
            updates.append('class_track')
        if enrollment.academic_year_id and student.registration_date_id != enrollment.academic_year_id:
            student.registration_date_id = enrollment.academic_year_id
            updates.append('registration_date')

    if updates:
        student.save(update_fields=updates)
