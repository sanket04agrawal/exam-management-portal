"""Public system endpoints: API index, health check and documentation."""
from app.controllers import system_controller as c
from app.routes import make_blueprint, route

ROUTES = [
    route('GET', '/', c.index, 'API name, version and useful links'),
    route('GET', '/api/health', c.health, 'Health of the database, Redis cache and Celery broker'),
    route('GET', '/api/docs', c.endpoints, 'Compact list of every endpoint'),
    route('GET', '/api/docs/openapi.json', c.openapi, 'OpenAPI 3 document of this API'),
]

system_bp = make_blueprint('system', '', ROUTES, tag='System', auth=False)
