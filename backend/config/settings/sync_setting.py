
import base64
from decouple import config

PLATFORM_SYNC_SECRET_KEY = config("PLATFORM_SYNC_SECRET_KEY", default="")
_UEP_001_KEY = config("PLATFORM_SYNC_ALLOWED_UEP_001_KEY", default=PLATFORM_SYNC_SECRET_KEY)
PLATFORM_SYNC_ALLOWED_SYSTEMS = {'uep-001': _UEP_001_KEY} if _UEP_001_KEY else {}

# SETUP FOR THIS SYSTEM (as a SENDER / Server):
# If this system pushes sync data TO other sub-systems:
PLATFORM_SYNC_SYSTEM_ID = "school-001"

# Performance tuning
PLATFORM_SYNC_REQUEST_TIMEOUT = 5     # seconds per request (keep low to avoid dev server timeout)
PLATFORM_SYNC_MAX_RETRIES = 2         # max attempts per system before giving up
PLATFORM_SYNC_RETRY_DELAY = 0.5       # seconds between retry attempts
PLATFORM_SYNC_TIMESTAMP_TOLERANCE = 600  # seconds (10 min) — reject older requests

# =============================================================================
# Gate Sync Settings (SYNC_*) — SMSP as Pure Receiver (Control Pushes -> SMSP)
# =============================================================================
IS_SYNC_RECIVER = config("IS_SYNC_RECIVER", default=True, cast=bool)
CONTROL_BACKEND_URL = config("CONTROL_BACKEND_URL", default="http://localhost:8101")
CONTROL_SYNC_SYSTEM_ID = config("CONTROL_SYNC_SYSTEM_ID", default="uds-001")
CONTROL_SYNC_SECRET_KEY = config(
    "CONTROL_SYNC_SECRET_KEY",
    default="b30d1f4437513f44f498d19464c5a348efda2cd4ed645d8b8be15b610c848b7f",
)

SYNC_REMOTE_BASE_URL = config("SYNC_REMOTE_BASE_URL", default=CONTROL_BACKEND_URL)
SYNC_SYSTEM_ID = config("SYNC_SYSTEM_ID", default="smsp-001")
SYNC_SECRET_KEY = config("SYNC_SECRET_KEY", default=CONTROL_SYNC_SECRET_KEY)
SYNC_ALLOWED_SYSTEMS = {
    CONTROL_SYNC_SYSTEM_ID: CONTROL_SYNC_SECRET_KEY,
    "control-001": CONTROL_SYNC_SECRET_KEY,
    "uds-001": CONTROL_SYNC_SECRET_KEY,
    "smsp-001": SYNC_SECRET_KEY,
    "school-001": SYNC_SECRET_KEY,
}
FACTORIES_PATH = "sync/factories"
SYNC_IGNORED_APPS = ['gate_sync', 'screens']
SYNC_IGNORED_MODELS = [

]

MODELS_WITHOUT_EXTERNAL_ID = [


    "User",
    "Organization",
    "UserType",
    "Country",
    # "Address",
    "Governorate",
    "Directorate",
    "Region",
    "CustomGroup",
    "Currency",
    "PrintReportSetting",
]

# =============================================================================
# Portal Service Sync — رابط API البوابة (عام)
# =============================================================================
PORTAL_API_URL = config("PORTAL_BACKEND_URL", default="http://localhost:33364")  # عنوان API نظام البوابة

# نوع هذا النظام — يحدد أي حقل مزامنة يخص هذا النظام
# القيم المتاحة: "university" | "school" | "institute"
PORTAL_SYNC_SYSTEM_TYPE = "school"
BATCH_SIZE = config("SYNC_BATCH_SIZE", default=200, cast=int)
SYNC_REQUEST_TIMEOUT = config("SYNC_REQUEST_TIMEOUT", default=120, cast=int)
SYNC_IMPORT_CHUNK_SIZE = config("SYNC_IMPORT_CHUNK_SIZE", default=200, cast=int)

# Change tracking mode: False = Django Signals (Phase 1), True = PostgreSQL Outbox Triggers (Phase 2)
GATE_SYNC_USE_PG_TRIGGERS = config("GATE_SYNC_USE_PG_TRIGGERS", default=False, cast=bool)

# Background Celery sync defaults (Phase 2)
GATE_SYNC_BACKGROUND_ENABLED = config("GATE_SYNC_BACKGROUND_ENABLED", default=False, cast=bool)
GATE_SYNC_BACKGROUND_THRESHOLD = config("GATE_SYNC_BACKGROUND_THRESHOLD", default=0, cast=int)
GATE_SYNC_BACKGROUND_EXECUTOR = config("GATE_SYNC_BACKGROUND_EXECUTOR", default="celery")
GATE_SYNC_NOTIFICATIONS_ENABLED = config("GATE_SYNC_NOTIFICATIONS_ENABLED", default=True, cast=bool)
GATE_SYNC_CHUNK_BATCHES = config("GATE_SYNC_CHUNK_BATCHES", default=10, cast=int)
GATE_SYNC_STALE_JOB_MINUTES = config("GATE_SYNC_STALE_JOB_MINUTES", default=5, cast=int)
GATE_SYNC_FILE_CHUNK_SIZE_MB = config("GATE_SYNC_FILE_CHUNK_SIZE_MB", default=5.0, cast=float)
GATE_SYNC_QUEUE = config("GATE_SYNC_QUEUE", default=f"{SYNC_SYSTEM_ID}.sync")
GATE_SYNC_HEAVY_QUEUE = config("GATE_SYNC_HEAVY_QUEUE", default=f"{SYNC_SYSTEM_ID}.sync_heavy")
GATE_SYNC_OUTBOX_POLL_SECONDS = config("GATE_SYNC_OUTBOX_POLL_SECONDS", default=10.0, cast=float)
GATE_SYNC_OUTBOX_RETENTION_DAYS = config("GATE_SYNC_OUTBOX_RETENTION_DAYS", default=7, cast=int)

# Optional bidirectional file/image sync settings
GATE_SYNC_FILES_ENABLED = config("GATE_SYNC_FILES_ENABLED", default=True, cast=bool)
GATE_SYNC_FILES_DEFAULT_ON = config("GATE_SYNC_FILES_DEFAULT_ON", default=False, cast=bool)
GATE_SYNC_FILES_MAX_SIZE_MB = config("GATE_SYNC_FILES_MAX_SIZE_MB", default=50, cast=int)
GATE_SYNC_FILES_MAX_REQUEST_MB = config("GATE_SYNC_FILES_MAX_REQUEST_MB", default=10, cast=int)
GATE_SYNC_MEDIA_BASE_URL = config("GATE_SYNC_MEDIA_BASE_URL", default="")
GATE_SYNC_ALLOWED_MEDIA_HOSTS = [
    h.strip() for h in config("GATE_SYNC_ALLOWED_MEDIA_HOSTS", default="").split(",") if h.strip()
]



# =============================================================================
# Integration اعدادات التكامل
# =============================================================================

SYSTEM_ID = SYNC_SYSTEM_ID
SYSTEM_PRIVATE_KEY_BASE64 = config("SYSTEM_PRIVATE_KEY_BASE64", default="")
ERP_PUBLIC_KEY_BASE64 = config("ERP_PUBLIC_KEY_BASE64", default="")
ERP_API_URL = config('ERP_BACKEND_URL', default="http://localhost:33362")
SYSTEM_PRIVATE_KEY = (
    base64.b64decode(SYSTEM_PRIVATE_KEY_BASE64).decode('utf-8')
    if SYSTEM_PRIVATE_KEY_BASE64
    else ""
)

TRUSTED_SYSTEMS = {
    'erp': {
        'public_key': (
            base64.b64decode(ERP_PUBLIC_KEY_BASE64).decode('utf-8')
            if ERP_PUBLIC_KEY_BASE64
            else ""
        ),
        'algorithm': 'RS256',
        'audience': SYSTEM_ID
    }
}


# ═══════════════════════════════════════════════════════════════════════════
# إعدادات التكامل مع النظام المالي (financial)
# Financial System Integration Settings
# ═══════════════════════════════════════════════════════════════════════════

# توكن المصادقة الداخلي بين النظامين (يجب أن يتطابق مع FINANCIAL_SYSTEM_TOKEN في .env الخاص بـ financial)
FINANCIAL_SYSTEM_TOKEN = config('FINANCIAL_SYSTEM_TOKEN', default='')
