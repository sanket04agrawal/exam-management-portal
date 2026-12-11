"""HTTP layer for the API index, health check and documentation."""
from flask import current_app, jsonify

from app.openapi import VERSION, build_spec
from app.services import system_service
from app.utils.responses import ok


def index():
    return ok(name='Examination Management Portal API', version=VERSION,
              health='/api/health', docs='/api/docs/openapi.json')


def health():
    data, status = system_service.health()
    return jsonify(data), status


def openapi():
    return jsonify(build_spec())


def endpoints():
    """A compact list of every endpoint (method, path, summary)."""
    rows = []
    for bp in current_app.blueprints.values():
        for r in getattr(bp, 'route_table', []):
            rows.append({'method': r['method'], 'path': (bp.url_prefix or '') + r['path'],
                         'summary': r['summary'],
                         'auth': bool(r.get('auth', bp.doc_auth))})
    return ok(endpoints=rows)
