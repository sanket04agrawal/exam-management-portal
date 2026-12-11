"""Health check: is the database, the Redis cache and the Celery broker reachable?"""
from flask import current_app
from sqlalchemy import text

from app.extensions import cache, db


def health():
    checks = {}
    try:
        db.session.execute(text('SELECT 1'))
        checks['database'] = 'ok'
    except Exception as exc:
        checks['database'] = f'error: {exc.__class__.__name__}'

    try:
        cache.set('health_check', 'ok', timeout=5)
        checks['cache'] = 'ok' if cache.get('health_check') == 'ok' else 'error'
    except Exception as exc:
        checks['cache'] = f'error: {exc.__class__.__name__}'

    try:
        celery_app = current_app.extensions['celery']
        with celery_app.connection_for_write() as connection:
            connection.ensure_connection(max_retries=1, timeout=2)
        checks['broker'] = 'ok'
    except Exception as exc:
        checks['broker'] = f'error: {exc.__class__.__name__}'

    healthy = checks['database'] == 'ok'
    status = 'ok' if all(v == 'ok' for v in checks.values()) else (
        'degraded' if healthy else 'down')
    return {'status': status, 'checks': checks}, (200 if healthy else 503)
