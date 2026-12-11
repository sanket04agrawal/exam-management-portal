"""CORS and security headers.

The frontend runs as a separate app (e.g. http://localhost:8080), so the browser
only lets it call this API if the response allows that origin. Origins come from
the CORS_ORIGINS setting. Written by hand because no extra library (flask-cors)
is allowed in this project.
"""
from flask import request

ALLOWED_HEADERS = 'Authorization, Content-Type'
ALLOWED_METHODS = 'GET, POST, PUT, PATCH, DELETE, OPTIONS'


def init_cors(app):
    origins = set(app.config['CORS_ORIGINS'])
    allow_any = '*' in origins

    @app.before_request
    def answer_preflight():
        # The browser sends OPTIONS before a cross-origin request with a token.
        # Answer it here, before any login check runs.
        if request.method == 'OPTIONS':
            return app.make_default_options_response()
        return None

    @app.after_request
    def add_headers(response):
        origin = request.headers.get('Origin')
        if origin and (allow_any or origin in origins):
            response.headers['Access-Control-Allow-Origin'] = origin
            response.headers['Access-Control-Allow-Headers'] = ALLOWED_HEADERS
            response.headers['Access-Control-Allow-Methods'] = ALLOWED_METHODS
            response.headers['Access-Control-Expose-Headers'] = 'Content-Disposition'
            response.headers['Access-Control-Max-Age'] = '600'
            response.vary.add('Origin')

        # Basic hardening for an API that only returns JSON / files
        response.headers.setdefault('X-Content-Type-Options', 'nosniff')
        response.headers.setdefault('X-Frame-Options', 'DENY')
        response.headers.setdefault('Referrer-Policy', 'no-referrer')
        if response.mimetype == 'application/json':
            response.headers.setdefault('Cache-Control', 'no-store')
        return response
