"""
Unified Platform Screens & Sync Bootstrapper (Wrapper Script)
=============================================================
Delegates directly to the single canonical Django management command:
    python3 backend/manage.py sync_all_screens

Can be executed from any working directory:
    python3 backend/scripts/setup/sync_all_screens.py
"""

import os
import sys

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.core.management import call_command


if __name__ == "__main__":
    call_command("sync_all_screens", *sys.argv[1:])
