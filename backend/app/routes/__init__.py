"""Routes: the URL table of the API.

Each routes file lists (METHOD, path, controller function, summary, docs-extras).
make_blueprint() turns the table into a Flask Blueprint and attaches the role
guard (middleware) that runs before every route in it. The same tables are used
to build the OpenAPI document (GET /api/docs/openapi.json), so the docs always
match the real routes.
"""
from flask import Blueprint


def route(method, path, view, summary, **extras):
    """extras (documentation only): body='SchemaName', query=[...], auth=False, tag='...'."""
    return {'method': method, 'path': path, 'view': view, 'summary': summary, **extras}


def make_blueprint(name, url_prefix, routes, guard=None, tag=None, auth=True):
    bp = Blueprint(name, __name__, url_prefix=url_prefix)
    if guard is not None:
        bp.before_request(guard)
    for r in routes:
        bp.add_url_rule(r['path'], endpoint=r['view'].__name__, view_func=r['view'],
                        methods=[r['method']])
    bp.route_table = routes
    bp.doc_tag = tag or name.capitalize()
    bp.doc_auth = auth
    return bp


def register_routes(app):
    from app.routes.admin_routes import admin_bp
    from app.routes.auth_routes import auth_bp
    from app.routes.examiner_routes import examiner_bp
    from app.routes.student_routes import student_bp
    from app.routes.system_routes import system_bp
    for bp in (system_bp, auth_bp, admin_bp, examiner_bp, student_bp):
        app.register_blueprint(bp)
