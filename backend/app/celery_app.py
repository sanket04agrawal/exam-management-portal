"""Celery is created from the Flask app (pattern from the official Flask docs).
FlaskTask runs every task inside the Flask app context so tasks can use the database."""
from celery import Celery, Task
from celery.signals import worker_process_init

from app.extensions import db


def celery_init_app(app):
    class FlaskTask(Task):
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery_app = Celery(app.name, task_cls=FlaskTask, include=['app.tasks'])
    celery_app.config_from_object(app.config['CELERY'])
    celery_app.set_default()
    app.extensions['celery'] = celery_app

    @worker_process_init.connect(weak=False)
    def fresh_database_connections(**kwargs):
        """The worker opens the database (create_app() creates tables / the admin) and then
        forks its child processes. A SQLite connection must never be shared across a fork:
        the children would fail with errors like MemoryError. So every child drops the
        connections it inherited (close=False leaves the parent's ones alone) and opens its own."""
        with app.app_context():
            db.engine.dispose(close=False)

    return celery_app
