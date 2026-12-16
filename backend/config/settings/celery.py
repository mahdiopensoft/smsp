from decouple import config

try:
    from OpenSoftCoreV41.gate_sync.celery_config import build_celery_broker_url
except ImportError:
    def build_celery_broker_url(default_host='127.0.0.1'):
        explicit_url = config('CELERY_BROKER_URL', default='').strip()
        if explicit_url:
            return explicit_url
        user = config('RABBITMQ_USER', default='guest')
        password = config('RABBITMQ_PASSWORD', default='guest')
        host = config('RABBITMQ_HOST', default=default_host)
        port = config('RABBITMQ_PORT', default=5672, cast=int)
        vhost = config('RABBITMQ_VHOST', default='')
        return f"amqp://{user}:{password}@{host}:{port}/{vhost}"

# ==========================================
# RabbitMQ Connection (from .env)
# ==========================================
RABBITMQ_USER = config('RABBITMQ_USER', default='guest')
RABBITMQ_PASSWORD = config('RABBITMQ_PASSWORD', default='guest')
RABBITMQ_HOST = config('RABBITMQ_HOST', default='127.0.0.1')
RABBITMQ_PORT = config('RABBITMQ_PORT', default=5672, cast=int)
RABBITMQ_VHOST = config('RABBITMQ_VHOST', default='')

# ==========================================
# Celery Settings (all driven by .env)
# ==========================================
CELERY_TASK_ALWAYS_EAGER = config('CELERY_TASK_ALWAYS_EAGER', default=False, cast=bool)
CELERY_BROKER_URL = build_celery_broker_url(default_host=RABBITMQ_HOST)
CELERY_RESULT_BACKEND = config('CELERY_RESULT_BACKEND', default='rpc://')

CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = config('CELERY_TIMEZONE', default='Asia/Riyadh')

CELERY_BROKER_HEARTBEAT = config('CELERY_BROKER_HEARTBEAT', default=600, cast=int)
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = config('CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP', default=True, cast=bool)
CELERY_WORKER_PREFETCH_MULTIPLIER = config('CELERY_WORKER_PREFETCH_MULTIPLIER', default=1, cast=int)
CELERY_TASK_ACKS_LATE = config('CELERY_TASK_ACKS_LATE', default=True, cast=bool)
CELERY_TASK_REJECT_ON_WORKER_LOST = config('CELERY_TASK_REJECT_ON_WORKER_LOST', default=True, cast=bool)
CELERY_TASK_SOFT_TIME_LIMIT = config('CELERY_TASK_SOFT_TIME_LIMIT', default=300, cast=int)
CELERY_TASK_TIME_LIMIT = config('CELERY_TASK_TIME_LIMIT', default=360, cast=int)

# Worker CLI / Docker reference settings
WORKER_APP = config('WORKER_APP', default='config.celery:app_integration')
WORKER_QUEUE = config('WORKER_QUEUE', default='smsp-001.events')
WORKER_LOG_LEVEL = config('WORKER_LOG_LEVEL', default='info')
WORKER_POOL = config('WORKER_POOL', default='eventlet')
WORKER_HOSTNAME = config('WORKER_HOSTNAME', default='qbank_worker@%h')

# Dedicated Gate Sync Worker settings (isolated from finance events & eventlet)
SYNC_WORKER_QUEUE = config('SYNC_WORKER_QUEUE', default='smsp-001.sync,smsp-001.sync_heavy')
SYNC_WORKER_POOL = config('SYNC_WORKER_POOL', default='prefork')
SYNC_WORKER_CONCURRENCY = config('SYNC_WORKER_CONCURRENCY', default=2, cast=int)
SYNC_WORKER_HOSTNAME = config('SYNC_WORKER_HOSTNAME', default='qbank_sync_worker@%h')
