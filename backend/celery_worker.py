"""Celery reads its app from here (run these inside backend/):
    celery -A celery_worker.celery_app worker --loglevel=info
    celery -A celery_worker.celery_app beat --loglevel=info
"""
from app import create_app

flask_app = create_app()
celery_app = flask_app.extensions['celery']
