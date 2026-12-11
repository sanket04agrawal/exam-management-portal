"""Application settings.

Every value can be changed with an environment variable (or a line in backend/.env),
so nothing secret or machine-specific has to be edited in the code.
"""
import os
from datetime import timedelta

from celery.schedules import crontab

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))


def read_env_file(path):
    """Parse a .env file (KEY=VALUE per line, # comments).
    Returns (values, duplicated_keys). If a key appears more than once,
    the LAST line wins - the same rule as other .env tools."""
    values, duplicates = {}, []
    if not os.path.exists(path):
        return values, duplicates
    with open(path, encoding='utf-8') as file:
        for line in file:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, value = line.split('=', 1)
            key = key.strip()
            if key in values and key not in duplicates:
                duplicates.append(key)
            values[key] = value.strip().strip('"').strip("'")
    return values, duplicates


def load_env_file(path):
    """Put the .env values into os.environ. Values already set in the real environment
    always win. Written by hand because no extra library (python-dotenv) is allowed.
    Returns the keys that appear more than once in the file (create_app() warns about them)."""
    values, duplicates = read_env_file(path)
    for key, value in values.items():
        os.environ.setdefault(key, value)
    return duplicates


# the backend's own settings file
ENV_FILE_DUPLICATES = load_env_file(os.path.join(BACKEND_DIR, '.env'))


def env(name, default=None):
    return os.environ.get(name, default)


def env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ('1', 'true', 'yes', 'on')


def env_list(name, default=''):
    return [item.strip() for item in env(name, default).split(',') if item.strip()]


REDIS_URL = env('REDIS_URL', 'redis://localhost:6379')
DEV_SECRET = 'dev-only-secret-change-me'


class Config:
    DEBUG = env_bool('FLASK_DEBUG', False)
    TESTING = False

    SECRET_KEY = env('SECRET_KEY', DEV_SECRET)
    MAX_CONTENT_LENGTH = 1024 * 1024  # reject request bodies larger than 1 MB

    # ---- SQLite only. A relative path is created inside backend/instance/ ----
    SQLALCHEMY_DATABASE_URI = env('DATABASE_URL', 'sqlite:///exam_portal_v2.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # ---- JWT token authentication (Flask-JWT-Extended) ----
    JWT_SECRET_KEY = env('JWT_SECRET_KEY', DEV_SECRET + '-jwt-0123456789abcdef')
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=int(env('JWT_EXPIRES_HOURS', 12)))

    # ---- The one and only admin, created programmatically on first run ----
    ADMIN_NAME = env('ADMIN_NAME', 'Administrator')
    ADMIN_EMAIL = env('ADMIN_EMAIL', 'admin@emp.com')
    ADMIN_PASSWORD = env('ADMIN_PASSWORD', 'admin123')

    # ---- CORS: which frontend origins may call this API ----
    CORS_ORIGINS = env_list('CORS_ORIGINS', 'http://localhost:8080,http://127.0.0.1:8080')

    # ---- Login protection: lock an email after too many wrong passwords ----
    LOGIN_MAX_ATTEMPTS = int(env('LOGIN_MAX_ATTEMPTS', 10))
    LOGIN_LOCK_SECONDS = int(env('LOGIN_LOCK_SECONDS', 15 * 60))

    # ---- Pagination ----
    DEFAULT_PAGE_SIZE = 20
    MAX_PAGE_SIZE = 100

    # ---- Redis cache (Flask-Caching) ----
    # Set CACHE_TYPE=SimpleCache to run without Redis (testing only).
    CACHE_TYPE = env('CACHE_TYPE', 'RedisCache')
    CACHE_REDIS_URL = env('CACHE_REDIS_URL', f'{REDIS_URL}/2')
    CACHE_DEFAULT_TIMEOUT = 300  # seconds
    CACHE_KEY_PREFIX = 'emp_'
    # Fail fast when Redis is down (the API then reads from SQLite instead)
    CACHE_OPTIONS = ({'socket_connect_timeout': 1, 'socket_timeout': 2}
                     if CACHE_TYPE == 'RedisCache' else {})

    # ---- Celery (Redis is the broker and stores task results) ----
    CELERY = {
        'broker_url': env('CELERY_BROKER_URL', f'{REDIS_URL}/0'),
        'result_backend': env('CELERY_RESULT_BACKEND', f'{REDIS_URL}/1'),
        'timezone': env('TIMEZONE', 'Asia/Kolkata'),
        'task_ignore_result': False,
        # Fail fast (instead of retrying for ~20 s) if Redis is not running,
        # so a booking is never slowed down by a notification that cannot be queued.
        'broker_connection_timeout': 2,
        'redis_socket_connect_timeout': 2,
        'task_publish_retry_policy': {'max_retries': 1, 'interval_start': 0,
                                      'interval_step': 0.2, 'interval_max': 0.5},
        'result_backend_transport_options': {'retry_policy': {'max_retries': 1}},
        'beat_schedule': {
            # a. Daily reminder for examinations happening today or tomorrow
            'daily-exam-reminder': {
                'task': 'tasks.send_daily_reminders',
                'schedule': crontab(hour=int(env('REMINDER_HOUR', 8)), minute=0),
            },
            # b. Monthly report on the 1st of every month
            'monthly-exam-report': {
                'task': 'tasks.send_monthly_report',
                'schedule': crontab(day_of_month=1, hour=int(env('REPORT_HOUR', 9)), minute=0),
            },
        },
    }

    # ---- Email (SMTP) ----
    # Default: Mailpit on localhost:1025 catches every email locally (no login, no encryption).
    # Real provider (e.g. Gmail): set MAIL_SERVER/MAIL_PORT, MAIL_USERNAME/MAIL_PASSWORD and
    # MAIL_USE_TLS=true (port 587, STARTTLS) or MAIL_USE_SSL=true (port 465).
    MAIL_SERVER = env('MAIL_SERVER', 'localhost')
    MAIL_PORT = int(env('MAIL_PORT', 1025))
    MAIL_USERNAME = env('MAIL_USERNAME', '')
    MAIL_PASSWORD = env('MAIL_PASSWORD', '')
    MAIL_USE_TLS = env_bool('MAIL_USE_TLS', False)
    MAIL_USE_SSL = env_bool('MAIL_USE_SSL', False)
    MAIL_SENDER = env('MAIL_SENDER', 'Examination Portal <noreply@emp.com>')
    MAIL_SUPPRESS_SEND = env_bool('MAIL_SUPPRESS_SEND', False)  # True = keep emails in memory

    # Optional Google Chat webhook for the daily reminders (leave empty to skip)
    GCHAT_WEBHOOK_URL = env('GCHAT_WEBHOOK_URL', '')

    # Where the background jobs write their files
    EXPORT_FOLDER = env('EXPORT_FOLDER', os.path.join(BACKEND_DIR, 'exports'))
    REPORT_FOLDER = env('REPORT_FOLDER', os.path.join(BACKEND_DIR, 'reports'))


class TestConfig(Config):
    """Used by the automated tests: temporary database, no Redis, no real email."""
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = 'sqlite://'  # in-memory
    CACHE_TYPE = 'SimpleCache'
    CACHE_OPTIONS = {}
    MAIL_SUPPRESS_SEND = True
    LOGIN_MAX_ATTEMPTS = 3
    PASSWORD_HASH_METHOD = 'pbkdf2:sha256:1000'  # fast hashing for tests only
    CELERY = dict(Config.CELERY, **{
        'broker_url': 'memory://',
        'result_backend': 'cache+memory://',
        'task_always_eager': True,
        'task_eager_propagates': True,
        'task_store_eager_result': True,
    })
