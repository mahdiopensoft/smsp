"""
إعدادات التسجيل - Logging Settings
"""
import logging.handlers
import os
import shutil
import time
from pathlib import Path
from decouple import config

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class SafeRotatingFileHandler(logging.handlers.RotatingFileHandler):
    """
    Windows-safe RotatingFileHandler:
    - Uses delay=True by default so Django autoreload watcher processes do not
      hold unnecessary open file handles.
    - Handles WinError 32 / PermissionError during rollover via copy-and-truncate,
      and falls back to a silent cooldown so console output is never spammed.
    """

    ROLLOVER_RETRY_COOLDOWN_SECONDS = 60.0

    def __init__(self, filename, mode='a', maxBytes=0, backupCount=0,
                 encoding=None, delay=True, errors=None):
        self._next_rollover_retry = 0.0
        super().__init__(
            filename,
            mode=mode,
            maxBytes=maxBytes,
            backupCount=backupCount,
            encoding=encoding,
            delay=delay,
            errors=errors,
        )

    def shouldRollover(self, record):
        if self._next_rollover_retry and time.monotonic() < self._next_rollover_retry:
            return 0
        return super().shouldRollover(record)

    def doRollover(self):
        try:
            super().doRollover()
            self._next_rollover_retry = 0.0
            return
        except PermissionError:
            pass
        except OSError as exc:
            if getattr(exc, 'winerror', None) not in (5, 32):
                raise

        # Fallback for Windows file locks (e.g. Django autoreload parent+child):
        # 1) Try copy-and-truncate so the log still rotates cleanly.
        if self.stream:
            try:
                self.stream.flush()
                self.stream.close()
            except OSError:
                pass
            self.stream = None

        try:
            if self.backupCount > 0 and os.path.exists(self.baseFilename):
                for i in range(self.backupCount - 1, 0, -1):
                    sfn = self.rotation_filename(f"{self.baseFilename}.{i}")
                    dfn = self.rotation_filename(f"{self.baseFilename}.{i + 1}")
                    if os.path.exists(sfn):
                        if os.path.exists(dfn):
                            os.remove(dfn)
                        os.replace(sfn, dfn)

                dfn = self.rotation_filename(f"{self.baseFilename}.1")
                if os.path.exists(dfn):
                    os.remove(dfn)
                shutil.copyfile(self.baseFilename, dfn)

            with open(self.baseFilename, 'r+b') as fh:
                fh.truncate(0)

            self._next_rollover_retry = 0.0
        except OSError:
            # 2) File is exclusively locked — keep appending and back off retries.
            self._next_rollover_retry = (
                time.monotonic() + self.ROLLOVER_RETRY_COOLDOWN_SECONDS
            )

        if not self.delay:
            self.stream = self._open()

# ═══════════════════════════════════════════════════════════════════════════════
# 📋 مستوى التسجيل
# ═══════════════════════════════════════════════════════════════════════════════
LOG_LEVEL = config('LOG_LEVEL', default='INFO')

# ═══════════════════════════════════════════════════════════════════════════════
# 📁 مسار ملفات السجلات
# ═══════════════════════════════════════════════════════════════════════════════
LOG_DIR = BASE_DIR / 'logs'
LOG_DIR.mkdir(exist_ok=True)

# ═══════════════════════════════════════════════════════════════════════════════
# 🔧 إعدادات Logging
# ═══════════════════════════════════════════════════════════════════════════════
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    
    # صيغ التنسيق
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {asctime} {message}',
            'style': '{',
        },
        'json': {
            'format': '{"level": "%(levelname)s", "time": "%(asctime)s", "module": "%(module)s", "message": "%(message)s"}',
        },
    },
    
    # معالجات السجلات
    'handlers': {
        # طباعة في وحدة التحكم
        'console': {
            'level': 'DEBUG',
            'class': 'logging.StreamHandler',
            'formatter': 'simple',
        },
        
        # ملف السجلات العام
        'file': {
            'level': 'INFO',
            'class': 'config.settings.logging_config.SafeRotatingFileHandler',
            'filename': LOG_DIR / 'app.log',
            'maxBytes': 10 * 1024 * 1024,  # 10 MB
            'backupCount': 5,
            'formatter': 'verbose',
            'encoding': 'utf-8',
            'delay': True,
        },
        
        # ملف الأخطاء
        'error_file': {
            'level': 'ERROR',
            'class': 'config.settings.logging_config.SafeRotatingFileHandler',
            'filename': LOG_DIR / 'error.log',
            'maxBytes': 10 * 1024 * 1024,  # 10 MB
            'backupCount': 10,
            'formatter': 'verbose',
            'encoding': 'utf-8',
            'delay': True,
        },
        
        # ملف سجلات الأمان
        'security_file': {
            'level': 'INFO',
            'class': 'config.settings.logging_config.SafeRotatingFileHandler',
            'filename': LOG_DIR / 'security.log',
            'maxBytes': 10 * 1024 * 1024,  # 10 MB
            'backupCount': 10,
            'formatter': 'verbose',
            'encoding': 'utf-8',
            'delay': True,
        },
        
        # ملف سجلات SQL (للتطوير)
        'sql_file': {
            'level': 'DEBUG',
            'class': 'config.settings.logging_config.SafeRotatingFileHandler',
            'filename': LOG_DIR / 'sql.log',
            'maxBytes': 10 * 1024 * 1024,  # 10 MB
            'backupCount': 3,
            'formatter': 'simple',
            'encoding': 'utf-8',
            'delay': True,
        },
    },
    
    # المسجلات
    'loggers': {
        # Django
        'django': {
            'handlers': ['console', 'file'],
            'level': LOG_LEVEL,
            'propagate': False,
        },
        
        # Django Security
        'django.security': {
            'handlers': ['security_file', 'console'],
            'level': 'INFO',
            'propagate': False,
        },
        
        # Django Request
        'django.request': {
            'handlers': ['error_file', 'console'],
            'level': 'ERROR',
            'propagate': False,
        },
        
        # Django Database
        'django.db.backends': {
            'handlers': ['sql_file'],
            'level': 'DEBUG' if config('LOG_SQL', default=False, cast=bool) else 'INFO',
            'propagate': False,
        },
        
        # التطبيقات المحلية
        'system_management': {
            'handlers': ['console', 'file'],
            'level': LOG_LEVEL,
            'propagate': False,
        },
        'academic_affairs': {
            'handlers': ['console', 'file'],
            'level': LOG_LEVEL,
            'propagate': False,
        },
        'student_affairs': {
            'handlers': ['console', 'file'],
            'level': LOG_LEVEL,
            'propagate': False,
        },
    },
    
    # المسجل الجذر
    'root': {
        'handlers': ['console', 'file'],
        'level': LOG_LEVEL,
    },
}
