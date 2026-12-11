"""The one exception type used for every expected error in the API.

Raise ApiError anywhere (controller or service). The central error handler in
app/middleware/errors.py turns it into a JSON response:
    {"message": "...", "error": "conflict", "status": 409}
"""

ERROR_CODES = {
    400: 'bad_request',
    401: 'unauthorized',
    403: 'forbidden',
    404: 'not_found',
    405: 'method_not_allowed',
    409: 'conflict',
    413: 'payload_too_large',
    415: 'unsupported_media_type',
    422: 'unprocessable_entity',
    429: 'too_many_requests',
    500: 'server_error',
    503: 'service_unavailable',
}


class ApiError(Exception):
    def __init__(self, message, status=400, details=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.details = details

    def to_dict(self):
        data = {'message': self.message, 'error': ERROR_CODES.get(self.status, 'error'),
                'status': self.status}
        if self.details:
            data['details'] = self.details
        return data


def not_found(label='Record'):
    return ApiError(f'{label} not found.', 404)


def conflict(message):
    return ApiError(message, 409)
