"""
One-command SMSP Database Reset Utility (reset_smsp_data)
=========================================================
Deletes all operational, academic, bank, exam, OMR, log, and non-admin user data
while preserving:
  - The Super Admin account (default: `ibrahim`, configurable via --keep-username)
  - The root Organization linked to that admin account (e.g. id=1)
  - All Screens, Systems, and ScreenPermissions (`screen` DB)
  - Static Geography & Currency tables (Country, Governorate, Directorate, Region, Currency)
  - Base UserTypes (`usermanager_usertype`) & default PrintSettingsProfile
  - Gate Sync group/screen definitions (logs cleared and org statuses reset to 1)

Usage:
    python backend/manage.py reset_smsp_data
    python backend/manage.py reset_smsp_data --dry-run
    python backend/manage.py reset_smsp_data --keep-username ibrahim --keep-groups
    python backend/manage.py reset_smsp_data --keep-users --keep-logs
"""

from __future__ import annotations

from django.apps import apps
from django.core.management import BaseCommand, call_command
from django.db import connections, transaction


# Tables on `default` DB that are NEVER wiped
PRESERVED_DEFAULT_TABLES = {
    "django_migrations",
    "django_content_type",
    "auth_permission",
    "django_session",
    "common_country",
    "common_governorate",
    "common_directorate",
    "common_region",
    "common_currency",
    "usermanager_usertype",
    "exams_print_settings_profile",
}

# Tables on `default` DB handled selectively (keeping only the admin user / root org)
SELECTIVE_DEFAULT_TABLES = {
    "usermanager_user",
    "common_organization",
    "usermanager_customgroup",
    "usermanager_customusergroup",
    "usermanager_usersessioninfo",
    "token_blacklist_outstandingtoken",
    "token_blacklist_blacklistedtoken",
    "advanced_user_chat_profiles",
}

LOG_TABLES = (
    "log_actionlog",
    "log_operation",
    "log_screenlog",
    "log_securityauditlog",
)


def _reset_pg_sequences(db_alias: str, tables: list[str] | None = None) -> int:
    """Reset PostgreSQL serial/identity sequences for tables having an `id` column."""
    conn = connections[db_alias]
    if conn.vendor != "postgresql":
        return 0
    fixed = 0
    with conn.cursor() as cursor:
        if tables is None:
            cursor.execute(
                """
                SELECT c.table_name, pg_get_serial_sequence('"' || c.table_name || '"', 'id') AS seq
                FROM information_schema.columns c
                JOIN information_schema.tables t
                  ON t.table_schema = c.table_schema AND t.table_name = c.table_name
                WHERE c.table_schema = 'public' AND t.table_type = 'BASE TABLE' AND c.column_name = 'id'
                ORDER BY c.table_name
                """
            )
            rows = cursor.fetchall()
        else:
            rows = []
            for tbl in tables:
                cursor.execute("SELECT pg_get_serial_sequence(%s, 'id')", [f'"{tbl}"'])
                res = cursor.fetchone()
                if res and res[0]:
                    rows.append((tbl, res[0]))

        for tbl, seq in rows:
            if seq:
                cursor.execute(
                    f'SELECT setval(\'{seq}\', COALESCE((SELECT MAX(id) FROM "{tbl}"), 0) + 1, false)'
                )
                fixed += 1
    return fixed


def _fk_topological_delete_order(db_alias: str, target_tables: set[str]) -> list[str]:
    """Order tables so child tables (referencing parents) are deleted before parents."""
    deps: dict[str, set[str]] = {t: set() for t in target_tables}
    with connections[db_alias].cursor() as cursor:
        cursor.execute(
            """
            SELECT tc.table_name AS child_table, ccu.table_name AS parent_table
            FROM information_schema.table_constraints tc
            JOIN information_schema.constraint_column_usage ccu
              ON ccu.constraint_name = tc.constraint_name AND ccu.table_schema = tc.table_schema
            WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = 'public'
            """
        )
        for child, parent in cursor.fetchall():
            if child in target_tables and parent in target_tables and child != parent:
                # parent depends on child being deleted first
                deps[parent].add(child)

    ordered: list[str] = []
    remaining = {t: set(d) for t, d in deps.items()}
    while remaining:
        ready = sorted([t for t, d in remaining.items() if not d])
        if not ready:
            # Break any cycle deterministically
            ready = [sorted(remaining.keys())[0]]
        for t in ready:
            ordered.append(t)
            remaining.pop(t, None)
        for d in remaining.values():
            d.difference_update(ready)
    return ordered


class Command(BaseCommand):
    help = (
        "Reset all SMSP operational data and non-admin accounts while preserving "
        "the admin account (default: ibrahim), Screens, static Geography, root Organization, "
        "and resetting all database sequences."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--keep-username",
            type=str,
            default="ibrahim",
            help="Admin username to preserve (default: ibrahim).",
        )
        parser.add_argument(
            "--keep-users",
            action="store_true",
            help="Keep existing non-student user accounts (only remove std_* accounts).",
        )
        parser.add_argument(
            "--keep-groups",
            action="store_true",
            help="Keep CustomGroup and GroupScreenPermission records.",
        )
        parser.add_argument(
            "--keep-logs",
            action="store_true",
            help="Do not clear tables in the `log` database.",
        )
        parser.add_argument(
            "--skip-gate-sync",
            action="store_true",
            help="Skip re-running setup_control_gate_sync after reset.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Preview what would be deleted without modifying any database.",
        )

    def handle(self, *args, **options):
        keep_username = (options.get("keep_username") or "ibrahim").strip()
        keep_users = bool(options.get("keep_users"))
        keep_groups = bool(options.get("keep_groups"))
        keep_logs = bool(options.get("keep_logs"))
        skip_gate_sync = bool(options.get("skip_gate_sync"))
        dry_run = bool(options.get("dry_run"))

        User = apps.get_model("usermanager", "User")
        admin_user = (
            User.objects.filter(username=keep_username, is_deleted=False).first()
            or User.objects.filter(is_superuser=True, is_deleted=False).order_by("id").first()
        )
        if not admin_user:
            self.stderr.write(
                self.style.ERROR(
                    f"Could not find admin user '{keep_username}' or any active superuser. Aborting."
                )
            )
            return

        admin_id = admin_user.id
        root_org_id = admin_user.fk_organization_id or 1

        with connections["default"].cursor() as cursor:
            cursor.execute("SELECT ex_id FROM common_organization WHERE id = %s", [root_org_id])
            row = cursor.fetchone()
            root_org_ex_id = str(row[0]) if row and row[0] else ""

            cursor.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                ORDER BY table_name
                """
            )
            all_default_tables = [r[0] for r in cursor.fetchall()]

        operational_tables = {
            t
            for t in all_default_tables
            if t not in PRESERVED_DEFAULT_TABLES and t not in SELECTIVE_DEFAULT_TABLES
        }
        delete_order = _fk_topological_delete_order("default", operational_tables)

        self.stdout.write(self.style.MIGRATE_HEADING("=" * 74))
        self.stdout.write(
            self.style.MIGRATE_HEADING(
                f"  SMSP Data Reset {'(DRY RUN) ' if dry_run else ''}— Keeping admin='{admin_user.username}' (id={admin_id}), org_id={root_org_id}"
            )
        )
        self.stdout.write(self.style.MIGRATE_HEADING("=" * 74))

        if dry_run:
            with connections["default"].cursor() as cursor:
                for tbl in delete_order:
                    cursor.execute('SELECT COUNT(*) FROM "' + tbl + '"')
                    cnt = cursor.fetchone()[0]
                    if cnt:
                        self.stdout.write(f"  [default] would delete {cnt} rows from {tbl}")
                if not keep_users:
                    cursor.execute("SELECT COUNT(*) FROM usermanager_user WHERE id <> %s", [admin_id])
                    self.stdout.write(f"  [default] would delete {cursor.fetchone()[0]} users (keeping id={admin_id})")
                cursor.execute("SELECT COUNT(*) FROM common_organization WHERE id <> %s", [root_org_id])
                self.stdout.write(f"  [default] would delete {cursor.fetchone()[0]} organizations (keeping id={root_org_id})")
                if not keep_groups:
                    cursor.execute("SELECT COUNT(*) FROM usermanager_customgroup")
                    self.stdout.write(f"  [default] would delete {cursor.fetchone()[0]} CustomGroups")
            if not keep_logs and "log" in connections:
                with connections["log"].cursor() as cursor:
                    for tbl in LOG_TABLES:
                        cursor.execute('SELECT COUNT(*) FROM "' + tbl + '"')
                        cnt = cursor.fetchone()[0]
                        if cnt:
                            self.stdout.write(f"  [log] would delete {cnt} rows from {tbl}")
            self.stdout.write(self.style.WARNING("Dry-run complete. No data was modified."))
            return

        # 1. Clean `default` DB atomically
        with transaction.atomic(using="default"):
            with connections["default"].cursor() as cursor:
                for tbl in delete_order:
                    cursor.execute('SELECT COUNT(*) FROM "' + tbl + '"')
                    if cursor.fetchone()[0] == 0:
                        continue
                    cursor.execute('DELETE FROM "' + tbl + '"')
                    self.stdout.write(f"  [default] deleted {cursor.rowcount} rows from {tbl}")

                if not keep_users:
                    cursor.execute("DELETE FROM usermanager_customusergroup WHERE fk_user_id <> %s", [admin_id])
                    cursor.execute("DELETE FROM usermanager_usersessioninfo WHERE user_id <> %s", [admin_id])
                    cursor.execute(
                        "DELETE FROM token_blacklist_blacklistedtoken "
                        "WHERE token_id IN (SELECT id FROM token_blacklist_outstandingtoken WHERE user_id <> %s OR user_id IS NULL)",
                        [admin_id],
                    )
                    cursor.execute(
                        "DELETE FROM token_blacklist_outstandingtoken WHERE user_id <> %s OR user_id IS NULL",
                        [admin_id],
                    )
                    cursor.execute("DELETE FROM advanced_user_chat_profiles WHERE user_id <> %s", [admin_id])
                    cursor.execute("UPDATE usermanager_user SET approved_by_id = NULL WHERE id <> %s", [admin_id])
                    cursor.execute("DELETE FROM usermanager_user WHERE id <> %s", [admin_id])
                    self.stdout.write(f"  [default] deleted {cursor.rowcount} non-admin users (kept '{admin_user.username}')")
                else:
                    cursor.execute("DELETE FROM usermanager_user WHERE username LIKE 'std_%'")
                    if cursor.rowcount:
                        self.stdout.write(f"  [default] deleted {cursor.rowcount} std_* users")

                if not keep_groups:
                    cursor.execute("DELETE FROM usermanager_customusergroup")
                    cursor.execute("DELETE FROM usermanager_customgroup")
                    self.stdout.write(f"  [default] deleted {cursor.rowcount} CustomGroups")

                cursor.execute(
                    "UPDATE common_organization SET fk_parent_organization_id = NULL WHERE id <> %s",
                    [root_org_id],
                )
                cursor.execute("DELETE FROM common_organization WHERE id <> %s", [root_org_id])
                self.stdout.write(f"  [default] deleted {cursor.rowcount} organizations (kept id={root_org_id})")

                seq_fixed = _reset_pg_sequences("default")
                self.stdout.write(f"  [default] reset {seq_fixed} PostgreSQL sequences")

        # 2. Clean Gate Sync state & stale user permissions on `screen` DB (NEVER touch screens/systems)
        if "screen" in connections:
            with transaction.atomic(using="screen"):
                with connections["screen"].cursor() as cursor:
                    cursor.execute("DELETE FROM gate_sync_synclog")
                    self.stdout.write(f"  [screen] deleted {cursor.rowcount} rows from gate_sync_synclog")
                    cursor.execute("DELETE FROM gate_sync_syncobjectstatus")
                    if root_org_ex_id:
                        cursor.execute(
                            "DELETE FROM gate_sync_syncscreenorg WHERE fk_sync_org_ex_id::text <> %s",
                            [root_org_ex_id],
                        )
                        cursor.execute(
                            "UPDATE gate_sync_syncscreenorg SET status = 1 WHERE fk_sync_org_ex_id::text = %s",
                            [root_org_ex_id],
                        )
                    cursor.execute("UPDATE gate_sync_syncscreen SET last_synced_at = NULL")

                    if not keep_users:
                        for tbl in ("screens_userscreenpermission", "screens_usersystem", "screens_screensystemuser"):
                            cursor.execute(f'DELETE FROM "{tbl}" WHERE user_id <> %s', [admin_id])
                    if not keep_groups:
                        cursor.execute("DELETE FROM screens_groupscreenpermission")

                    _reset_pg_sequences(
                        "screen",
                        ["gate_sync_synclog", "gate_sync_syncobjectstatus", "gate_sync_syncscreenorg"],
                    )

        # 3. Clean `log` DB
        if not keep_logs and "log" in connections:
            with transaction.atomic(using="log"):
                with connections["log"].cursor() as cursor:
                    for tbl in LOG_TABLES:
                        cursor.execute('DELETE FROM "' + tbl + '"')
                        if cursor.rowcount:
                            self.stdout.write(f"  [log] deleted {cursor.rowcount} rows from {tbl}")
                    _reset_pg_sequences("log", list(LOG_TABLES))

        # 4. Re-register Gate Sync receiver screens
        if not skip_gate_sync:
            call_command("setup_control_gate_sync")

        self.stdout.write(self.style.SUCCESS("DONE: SMSP database reset completed safely."))
