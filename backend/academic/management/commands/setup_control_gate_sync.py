from django.core.management.base import BaseCommand
from sync.factories.default import register_control_sync_factories


class Command(BaseCommand):
    help = "Register all 18 Control <-> SMSP OpenSoftCoreV41.gate_sync receiver screens and SyncGroup."

    def add_arguments(self, parser):
        parser.add_argument(
            '--server-url',
            type=str,
            default=None,
            help='Override Control server base URL (default: settings.CONTROL_BACKEND_URL)',
        )

    def handle(self, *args, **options):
        group, count = register_control_sync_factories(server_url=options.get('server_url'))
        self.stdout.write(
            self.style.SUCCESS(
                f"Registered {count} Gate Sync screens under group '{group.name_en}' (id={group.id}, server_url={group.server_url})."
            )
        )
