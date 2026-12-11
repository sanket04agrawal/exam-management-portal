"""Field validators used to check every request body (backend validation).

Each function reads one field from a dict, checks it and returns a clean value,
or raises ApiError(400) with a message that can be shown to the user as-is.
"""
import math
import re
from datetime import datetime

from flask import request

from app.utils.errors import ApiError

EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[a-zA-Z]{2,}$')
PHONE_RE = re.compile(r'^[0-9+\- ]{7,15}$')
ROLL_RE = re.compile(r'^[A-Za-z0-9]+$')
CODE_RE = re.compile(r'^[A-Za-z0-9\-]+$')
PASSWORD_MIN = 8

TRUE_VALUES = (True, 1, 'true', 'True', '1', 'yes')
FALSE_VALUES = (False, 0, 'false', 'False', '0', 'no')


def json_body():
    """The JSON body of the request as a dict (empty dict if there is none)."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def text_field(data, field, label, required=True, max_len=200):
    value = data.get(field)
    if value is not None and not isinstance(value, (str, int, float)):
        raise ApiError(f'{label} must be text.')
    value = str(value).strip() if value is not None else ''
    if required and not value:
        raise ApiError(f'{label} is required.')
    if len(value) > max_len:
        raise ApiError(f'{label} must be at most {max_len} characters.')
    return value or None


def int_field(data, field, label, minimum=None, maximum=None, required=True):
    value = data.get(field)
    if value in (None, ''):
        if required:
            raise ApiError(f'{label} is required.')
        return None
    if isinstance(value, bool) or (isinstance(value, float) and not value.is_integer()):
        raise ApiError(f'{label} must be a whole number.')
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ApiError(f'{label} must be a whole number.')
    if minimum is not None and number < minimum:
        raise ApiError(f'{label} must be at least {minimum}.')
    if maximum is not None and number > maximum:
        raise ApiError(f'{label} must be at most {maximum}.')
    return number


def float_field(data, field, label, minimum=None, maximum=None):
    value = data.get(field)
    if isinstance(value, bool):
        raise ApiError(f'{label} must be a number.')
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ApiError(f'{label} must be a number.')
    if not math.isfinite(number):  # rejects "nan" and "inf"
        raise ApiError(f'{label} must be a number.')
    if minimum is not None and number < minimum:
        raise ApiError(f'{label} must be at least {minimum:g}.')
    if maximum is not None and number > maximum:
        raise ApiError(f'{label} must be at most {maximum:g}.')
    return number


def bool_field(data, field, label, required=True, default=None):
    value = data.get(field)
    if value is None:
        if required:
            raise ApiError(f'{label} is required (true or false).')
        return default
    if value in TRUE_VALUES:
        return True
    if value in FALSE_VALUES:
        return False
    raise ApiError(f'{label} must be true or false.')


def date_field(data, field, label):
    try:
        return datetime.strptime(str(data.get(field)), '%Y-%m-%d').date()
    except (TypeError, ValueError):
        raise ApiError(f'{label} must be a valid date (YYYY-MM-DD).')


def time_field(data, field, label):
    value = str(data.get(field))
    for fmt in ('%H:%M', '%H:%M:%S'):
        try:
            return datetime.strptime(value, fmt).time()
        except ValueError:
            continue
    raise ApiError(f'{label} must be a valid time (HH:MM).')


def choice_field(data, field, label, choices):
    value = data.get(field)
    if value not in choices:
        raise ApiError(f'{label} must be one of: {", ".join(choices)}.')
    return value


def id_list_field(data, field, label):
    """A JSON list of positive integer ids, e.g. "examiner_ids": [2, 3]."""
    values = data.get(field)
    if not isinstance(values, list):
        raise ApiError(f'{label} must be a list.')
    ids = set()
    for value in values:
        if isinstance(value, bool):
            raise ApiError(f'{label} must contain only ids.')
        try:
            ids.add(int(value))
        except (TypeError, ValueError):
            raise ApiError(f'{label} must contain only ids.')
    return ids


def email_field(data, field='email'):
    email = text_field(data, field, 'Email', max_len=120).lower()
    if not EMAIL_RE.match(email):
        raise ApiError('Please enter a valid email address.')
    return email


def phone_field(data, field='phone'):
    phone = text_field(data, field, 'Phone', required=False, max_len=15)
    if phone and not PHONE_RE.match(phone):
        raise ApiError('Phone must contain 7 to 15 digits.')
    return phone


def password_field(data, field='password', label='Password'):
    password = data.get(field) or ''
    if not isinstance(password, str) or len(password) < PASSWORD_MIN:
        raise ApiError(f'{label} must be at least {PASSWORD_MIN} characters.')
    if len(password) > 128:
        raise ApiError(f'{label} must be at most 128 characters.')
    return password


def roll_number_field(data, field='roll_number'):
    roll = text_field(data, field, 'Roll number', max_len=30).upper()
    if not ROLL_RE.match(roll):
        raise ApiError('Roll number may contain only letters and digits.')
    return roll


def code_field(data, field, label, max_len=20):
    code = text_field(data, field, label, max_len=max_len).upper()
    if not CODE_RE.match(code):
        raise ApiError(f'{label} may contain only letters, digits and "-".')
    return code


def url_field(data, field, label, max_len=300):
    url = text_field(data, field, label, required=False, max_len=max_len)
    if url and not url.startswith(('http://', 'https://')):
        raise ApiError(f'{label} must start with http:// or https://')
    return url


def like(text):
    """A LIKE pattern that matches `text` literally (%, _ and \\ in the search are escaped)."""
    escaped = text.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
    return f'%{escaped}%'
