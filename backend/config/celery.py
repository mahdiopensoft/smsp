import os
from decouple import config
from celery import Celery
from config.settings.sync_setting import SYSTEM_ID
from kombu import Exchange, Queue

FINANCE_COMMANDS_EXCHANGE = Exchange("finance.commands", "topic", durable=True, auto_delete=False)
FINANCE_EVENTS_EXCHANGE = Exchange("finance.events", "topic", durable=True, auto_delete=False)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
try:
    from OpenSoftCoreV41.gate_sync.celery_config import (
        build_celery_broker_url,
        configure_gate_sync_celery,
    )
except ImportError:
    from config.settings.celery import build_celery_broker_url

    def configure_gate_sync_celery(app_instance, system_id):
        return None

app_integration = Celery(
    main=f"{SYSTEM_ID}_integration",
    broker=build_celery_broker_url(),
    backend=config('CELERY_RESULT_BACKEND', default='rpc://'),
)
app_integration.config_from_object('django.conf:settings', namespace='CELERY')
PRINTING_QUEUE_NAME = f"{SYSTEM_ID}.printing"
GRADING_QUEUE_NAME = f"{SYSTEM_ID}.grading"

app_integration.conf.task_queues = (
    Queue(
        f"{SYSTEM_ID}.events",
        FINANCE_EVENTS_EXCHANGE,
        routing_key=f"{SYSTEM_ID}.#",
        durable=True,
        exclusive=False,
        auto_delete=False,
    ),
    Queue(
        PRINTING_QUEUE_NAME,
        routing_key=PRINTING_QUEUE_NAME,
        durable=True,
        exclusive=False,
        auto_delete=False,
    ),
    Queue(
        GRADING_QUEUE_NAME,
        routing_key=GRADING_QUEUE_NAME,
        durable=True,
        exclusive=False,
        auto_delete=False,
    ),
)
app_integration.conf.task_routes = {
    **(getattr(app_integration.conf, 'task_routes', None) or {}),
    'exams.run_direct_print_job': {'queue': PRINTING_QUEUE_NAME},
    'exams.run_exam_approval_job': {'queue': PRINTING_QUEUE_NAME},
    'exams.run_ready_models_import_job': {'queue': PRINTING_QUEUE_NAME},
    'omr.run_grading_job': {'queue': GRADING_QUEUE_NAME},
}
app_integration.conf.task_create_missing_queues = True
configure_gate_sync_celery(app_integration, SYSTEM_ID)
app_integration.autodiscover_tasks()

# Alias for celery CLI discovery (celery -A config inspect ping)
app = app_integration


@app_integration.task(bind=True)
def debug_task(self):
    print('Request: {0!r}'.format(self.request))
