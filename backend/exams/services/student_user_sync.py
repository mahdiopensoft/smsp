"""Bulk helper to ensure every Student has a linked auth User without N+1 SQL queries."""


def ensure_student_user_ids_bulk(students):
    """Create missing User records in bulk and update student.user_id in bulk."""
    missing = [s for s in students if not s.user_id]
    if not missing:
        return

    from django.contrib.auth import get_user_model
    from OpenSoftCoreV41.usermanager.models.UserType import UserType
    from academic.models import Student

    User = get_user_model()
    ut = UserType.objects.filter(name_en__iexact="student").first() or UserType.objects.first()

    username_map = {}
    for student in missing:
        username = f"std_{student.academic_number or student.id}"
        username_map.setdefault(username, []).append(student)

    all_usernames = list(username_map.keys())
    existing_users = {}
    for start in range(0, len(all_usernames), 1000):
        chunk = all_usernames[start:start + 1000]
        for u in User.objects.filter(username__in=chunk).only("id", "username"):
            existing_users[u.username] = u

    users_to_create = []
    for username, grp in username_map.items():
        if username in existing_users:
            continue
        sample = grp[0]
        kwargs = {
            "username": username,
            "first_name": (sample.name_ar or "طالب")[:30],
            "is_active": True,
        }
        if ut:
            kwargs["fk_user_type_id"] = ut.id
        users_to_create.append(User(**kwargs))

    if users_to_create:
        User.objects.bulk_create(users_to_create, batch_size=500, ignore_conflicts=True)
        for start in range(0, len(all_usernames), 1000):
            chunk = all_usernames[start:start + 1000]
            for u in User.objects.filter(username__in=chunk).only("id", "username"):
                existing_users[u.username] = u

    students_to_update = []
    for username, grp in username_map.items():
        user_obj = existing_users.get(username)
        if not user_obj:
            continue
        for student in grp:
            if student.user_id != user_obj.id:
                student.user_id = user_obj.id
                students_to_update.append(student)

    if students_to_update:
        Student.objects.bulk_update(students_to_update, ["user_id"], batch_size=500)
