"""Builds an OpenAPI 3 document from the route tables in app/routes/.
Served at GET /api/docs/openapi.json (paste it into any OpenAPI viewer, e.g. editor.swagger.io)."""
import re

from flask import current_app

VERSION = '2.0.0'
PATH_PARAM = re.compile(r'<(?:(\w+):)?(\w+)>')

S = {'type': 'string'}
I = {'type': 'integer'}
N = {'type': 'number'}
B = {'type': 'boolean'}
DATE = {'type': 'string', 'format': 'date', 'example': '2026-12-01'}
TIME = {'type': 'string', 'example': '10:00'}


def obj(required, **props):
    return {'type': 'object', 'required': required, 'properties': props}


SCHEMAS = {
    'Error': obj(['message', 'error', 'status'], message=S, error=S, status=I),
    'Pagination': obj(['page', 'per_page', 'total', 'pages'], page=I, per_page=I, total=I,
                      pages=I),
    'LoginInput': obj(['email', 'password'], email=S, password=S),
    'RegistrationInput': obj(['name', 'email', 'password', 'roll_number'], name=S, email=S,
                             password={'type': 'string', 'minLength': 8},
                             roll_number={'type': 'string', 'pattern': '^[A-Za-z0-9]+$'},
                             program=S, phone=S),
    'ProfileInput': obj(['name'], name=S, phone=S, program=S, designation=S,
                        current_password=S, new_password=S),
    'CourseInput': obj(['code', 'name', 'status'], code=S, name=S, description=S, credits=I,
                       status={'type': 'string', 'enum': ['Active', 'Inactive']}),
    'ExamInput': obj(['course_id', 'name', 'exam_type', 'duration_minutes', 'max_marks',
                      'slot_creation_start', 'slot_creation_end', 'booking_start',
                      'booking_end'],
                     course_id=I, name=S,
                     exam_type={'type': 'string',
                                'enum': ['Viva', 'Practical', 'Project Demo', 'Assessment']},
                     description=S, instructions=S, duration_minutes=I, max_marks=I,
                     slot_creation_start=DATE, slot_creation_end=DATE, booking_start=DATE,
                     booking_end=DATE),
    'StatusAction': obj(['action'], action={'type': 'string', 'enum': [
        'open_slot_creation', 'close_slot_creation', 'open_booking', 'close_booking',
        'complete']}),
    'ExaminerIds': obj(['examiner_ids'], examiner_ids={'type': 'array', 'items': I}),
    'RubricInput': obj(['criterion', 'max_marks', 'weightage'], criterion=S, max_marks=N,
                       weightage=N, description=S),
    'ExaminerInput': obj(['name', 'email', 'department'], name=S, email=S, phone=S,
                         department=S, designation=S,
                         password={'type': 'string', 'description': 'required when creating'},
                         is_active=B),
    'ActiveFlag': obj(['is_active'], is_active=B),
    'SlotInput': obj(['date', 'start_time', 'end_time', 'capacity'], date=DATE,
                     start_time=TIME, end_time=TIME, capacity=I, venue=S, meeting_link=S),
    'RescheduleSlotInput': obj(['date', 'start_time', 'end_time'], date=DATE, start_time=TIME,
                               end_time=TIME, venue=S, meeting_link=S),
    'ExaminerChange': obj(['examiner_id'], examiner_id=I),
    'SlotChoice': obj(['slot_id'], slot_id=I),
    'EvaluationInput': obj(['scores', 'remarks'], remarks=S, scores={
        'type': 'object', 'additionalProperties': N,
        'description': 'marks per rubric id, e.g. {"12": 8, "13": 9.5}'}),
}


def _error(description):
    return {'description': description,
            'content': {'application/json': {'schema': {'$ref': '#/components/schemas/Error'}}}}


def _operation(bp, r):
    full_path = (bp.url_prefix or '') + r['path']
    params = [{'name': name, 'in': 'path', 'required': True,
               'schema': I if converter == 'int' else S}
              for converter, name in PATH_PARAM.findall(full_path)]
    for q in r.get('query', []):
        name, _, hint = q.partition(' ')
        params.append({'name': name, 'in': 'query', 'required': False, 'schema': S,
                       **({'description': hint.strip('()')} if hint else {})})

    method = r['method']
    success = {'POST': '201' if r['view'].__name__.startswith(('create', 'register', 'book'))
               else '200'}.get(method, '200')
    if r['view'].__name__ in ('run_job', 'start_export'):
        success = '202'
    op = {
        'tags': [bp.doc_tag],
        'summary': r['summary'],
        'operationId': f'{bp.name}_{r["view"].__name__}',
        'parameters': params,
        'responses': {success: {'description': 'Success (JSON)'},
                      '400': _error('Validation error'),
                      '404': _error('Not found')},
    }
    if r.get('body'):
        op['requestBody'] = {'required': True, 'content': {'application/json': {
            'schema': {'$ref': f'#/components/schemas/{r["body"]}'}}}}
    if r.get('auth', bp.doc_auth):
        op['security'] = [{'bearerAuth': []}]
        op['responses']['401'] = _error('Missing, invalid or expired token')
        op['responses']['403'] = _error('Wrong role')
    return PATH_PARAM.sub(r'{\2}', full_path), method.lower(), op


def build_spec():
    paths = {}
    for bp in current_app.blueprints.values():
        for r in getattr(bp, 'route_table', []):
            path, method, op = _operation(bp, r)
            paths.setdefault(path, {})[method] = op
    return {
        'openapi': '3.0.3',
        'info': {'title': 'Examination Management Portal API', 'version': VERSION,
                 'description': 'REST API used by the Vue frontend. Errors always return '
                                '{"message", "error", "status"}. Lists accept page/per_page '
                                'and then include "pagination".'},
        'servers': [{'url': '/'}],
        'paths': paths,
        'components': {
            'securitySchemes': {'bearerAuth': {'type': 'http', 'scheme': 'bearer',
                                               'bearerFormat': 'JWT'}},
            'schemas': SCHEMAS,
        },
    }
