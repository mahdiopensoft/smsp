"""Idempotent JSON loader for platform Systems, base Screens, and ScreenPermissions.

Called automatically as Stage [0] inside `sync_all_screens` so a fresh deployment
or hosting server starts with all 10 Systems (IDs 1..10), every core/base screen
(Content Bank, Users, Chatting, Sync, Screen Management, Geo Hierarchy, etc.),
and their canonical operation permissions before programmatic sync stages run.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from django.apps import apps
from django.conf import settings
from django.core import serializers
from django.core.management.color import no_style
from django.db import connections, router, transaction

DEFAULT_FIXTURES_DIR = Path(settings.BASE_DIR) / "scripts" / "fixtures" / "screens"
SYSTEMS_FIXTURE = "01_screens_system.json"
SCREENS_FIXTURE = "02_screens_screen.json"
PERMS_FIXTURE = "03_screens_permission.json"


def _load_deserialized(path: Path):
    raw_text = path.read_text(encoding="utf-8")
    json.loads(raw_text)
    return list(serializers.deserialize("json", raw_text))


def _reset_sequences(db_alias: str, models: list[type]) -> None:
    conn = connections[db_alias]
    if conn.vendor != "postgresql" or not models:
        return
    sql_list = conn.ops.sequence_reset_sql(no_style(), models)
    if sql_list:
        with conn.cursor() as cursor:
            for sql in sql_list:
                cursor.execute(sql)


def load_systems_and_base_screens_from_json(
    fixture_dir: Path | str | None = None,
    *,
    skip_existing: bool = False,
) -> dict[str, Any]:
    """Load Systems, missing base Screens, and missing ScreenPermissions from JSON fixtures."""
    base_dir = Path(fixture_dir) if fixture_dir else DEFAULT_FIXTURES_DIR
    sys_path = base_dir / SYSTEMS_FIXTURE
    scr_path = base_dir / SCREENS_FIXTURE
    perm_path = base_dir / PERMS_FIXTURE

    if not sys_path.is_file():
        return {"loaded": False, "reason": f"missing {sys_path}"}

    System = apps.get_model("screens", "System")
    Screen = apps.get_model("screens", "Screen")
    ScreenPermission = apps.get_model("screens", "ScreenPermission")
    db_alias = router.db_for_write(System)

    systems_created = 0
    systems_updated = 0
    screens_created = 0
    perms_created = 0

    with transaction.atomic(using=db_alias):
        # 1. Systems (IDs 1..10) — always ensure all 10 platform systems exist
        existing_sys_ids = set(System.objects.using(db_alias).values_list("id", flat=True))
        for item in _load_deserialized(sys_path):
            obj = item.object
            if obj.pk in existing_sys_ids:
                if not skip_existing:
                    obj.is_deleted = False
                    item.save(using=db_alias)
                    systems_updated += 1
            else:
                obj.is_deleted = False
                item.save(using=db_alias)
                existing_sys_ids.add(obj.pk)
                systems_created += 1

        # 2. Base Screens — create any missing screen (by PK and normalized route)
        if scr_path.is_file():
            existing_scr_ids = set(Screen.objects.using(db_alias).values_list("id", flat=True))
            existing_routes = {
                r.strip("/")
                for r in Screen.objects.using(db_alias)
                .filter(is_deleted=False)
                .exclude(route__isnull=True)
                .exclude(route="")
                .values_list("route", flat=True)
            }
            for item in _load_deserialized(scr_path):
                obj = item.object
                norm_route = (obj.route or "").strip("/")
                if obj.pk in existing_scr_ids:
                    continue
                if norm_route and norm_route in existing_routes:
                    continue
                if obj.fk_parent_screen_id and obj.fk_parent_screen_id not in existing_scr_ids:
                    obj.fk_parent_screen_id = None
                obj.is_deleted = False
                item.save(using=db_alias)
                existing_scr_ids.add(obj.pk)
                if norm_route:
                    existing_routes.add(norm_route)
                screens_created += 1

        # 3. ScreenPermissions — create any missing (fk_screen_id, operation_type) pair
        if perm_path.is_file():
            active_scr_ids = set(
                Screen.objects.using(db_alias).filter(is_deleted=False).values_list("id", flat=True)
            )
            existing_pairs = set(
                ScreenPermission.objects.using(db_alias).values_list("fk_screen_id", "operation_type")
            )
            existing_perm_ids = set(
                ScreenPermission.objects.using(db_alias).values_list("id", flat=True)
            )
            for item in _load_deserialized(perm_path):
                obj = item.object
                if obj.fk_screen_id not in active_scr_ids:
                    continue
                pair = (obj.fk_screen_id, obj.operation_type)
                if pair in existing_pairs:
                    continue
                if obj.pk in existing_perm_ids:
                    obj.pk = None
                item.save(using=db_alias)
                existing_pairs.add(pair)
                if obj.pk:
                    existing_perm_ids.add(obj.pk)
                perms_created += 1

    _reset_sequences(db_alias, [System, Screen, ScreenPermission])
    return {
        "loaded": True,
        "db": db_alias,
        "systems_created": systems_created,
        "systems_updated": systems_updated,
        "screens_created": screens_created,
        "perms_created": perms_created,
    }
