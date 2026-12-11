"""The Flask REST API (backend only - the Vue frontend is a separate app in ../frontend).

Request flow:
    route table (app/routes)  ->  middleware (CORS, role guard)  ->  controller (app/controllers)
    ->  service (app/services, business rules + database)  ->  models (app/models.py)
    ->  JSON response  (errors are turned into JSON by app/middleware/errors.py)
"""
import logging

from flask import Flask

from app.celery_app import celery_init_app
from app.config import DEV_SECRET, ENV_FILE_DUPLICATES, Config
from app.extensions import cache, db, jwt
from app.middleware.cors import init_cors
from app.middleware.errors import register_error_handlers
from app.routes import register_routes


def ensure_indexes():
    """create_all() only creates missing tables. This also adds indexes that were
    introduced later to an existing database (CREATE INDEX IF NOT EXISTS)."""
    for table in db.metadata.sorted_tables:
        for index in table.indexes:
            index.create(bind=db.engine, checkfirst=True)


def create_app(config_class=Config, **overrides):
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.config.update(overrides)

    if not app.config['TESTING']:
        logging.basicConfig(level=logging.INFO,
                            format='%(asctime)s %(levelname)s %(name)s: %(message)s')

    db.init_app(app)
    jwt.init_app(app)
    cache.init_app(app)
    celery_init_app(app)

    init_cors(app)               # middleware: CORS preflight + headers
    register_error_handlers(app)  # middleware: every error becomes JSON
    register_routes(app)

    with app.app_context():
        db.create_all()  # creates every table from models.py (no manual DB creation)
        ensure_indexes()
        from app.services.auth_service import create_admin_if_missing
        create_admin_if_missing(app)

    if ENV_FILE_DUPLICATES and not app.config['TESTING']:
        app.logger.warning('backend/.env sets these more than once (the LAST line is used): %s. '
                           'Delete the old lines to avoid confusion.', ', '.join(ENV_FILE_DUPLICATES))

    using_dev_secret = (app.config['SECRET_KEY'] == DEV_SECRET
                        or app.config['JWT_SECRET_KEY'].startswith(DEV_SECRET))
    if using_dev_secret and not app.config['TESTING']:
        app.logger.warning('Using the development SECRET_KEY / JWT_SECRET_KEY. '
                           'Set real secrets in backend/.env before deploying.')
    return app
