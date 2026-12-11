"""Request schemas: turn a raw JSON body into a clean, validated dict.

Controllers call these before handing data to a service, so services only ever
receive values of the right type. Rules that need the database (duplicates,
time windows, ownership ...) are checked in the services instead.
"""
from app.models import COURSE_STATUSES, EXAM_TYPES
from app.utils.errors import ApiError
from app.utils.validators import (bool_field, choice_field, code_field, date_field, email_field,
                                  float_field, int_field, password_field, phone_field,
                                  roll_number_field, text_field, time_field, url_field)


def course_input(data):
    return {
        'code': code_field(data, 'code', 'Course code'),
        'name': text_field(data, 'name', 'Course name', max_len=150),
        'description': text_field(data, 'description', 'Description', required=False,
                                  max_len=1000),
        'credits': int_field(data, 'credits', 'Credits', 1, 20, required=False),
        'status': choice_field(data, 'status', 'Status', COURSE_STATUSES),
    }


def exam_input(data):
    fields = {
        'course_id': int_field(data, 'course_id', 'Course', 1),
        'name': text_field(data, 'name', 'Examination name', max_len=150),
        'exam_type': choice_field(data, 'exam_type', 'Examination type', EXAM_TYPES),
        'description': text_field(data, 'description', 'Description', required=False,
                                  max_len=1000),
        'instructions': text_field(data, 'instructions', 'Instructions', required=False,
                                   max_len=1000),
        'duration_minutes': int_field(data, 'duration_minutes', 'Duration', 5, 600),
        'max_marks': int_field(data, 'max_marks', 'Maximum marks', 1, 1000),
        'slot_creation_start': date_field(data, 'slot_creation_start', 'Slot creation start date'),
        'slot_creation_end': date_field(data, 'slot_creation_end', 'Slot creation end date'),
        'booking_start': date_field(data, 'booking_start', 'Booking start date'),
        'booking_end': date_field(data, 'booking_end', 'Booking end date'),
    }
    if fields['slot_creation_start'] > fields['slot_creation_end']:
        raise ApiError('Slot creation must start on or before it ends.')
    if fields['booking_start'] > fields['booking_end']:
        raise ApiError('Booking must start on or before it ends.')
    if fields['slot_creation_end'] > fields['booking_start']:
        raise ApiError('Slot creation must end on or before booking starts.')
    return fields


def rubric_input(data):
    return {
        'criterion': text_field(data, 'criterion', 'Criterion name', max_len=100),
        'max_marks': float_field(data, 'max_marks', 'Maximum marks', 0.5, 1000),
        'weightage': float_field(data, 'weightage', 'Weightage', 0.5, 100),
        'description': text_field(data, 'description', 'Description', required=False,
                                  max_len=500),
    }


def examiner_input(data, creating):
    fields = {
        'name': text_field(data, 'name', 'Name', max_len=100),
        'email': email_field(data),
        'phone': phone_field(data),
        'department': text_field(data, 'department', 'Department', max_len=100),
        'designation': text_field(data, 'designation', 'Designation', required=False,
                                  max_len=100),
        'password': None,
        'is_active': None,
    }
    if creating or data.get('password'):
        fields['password'] = password_field(data)
    if not creating:
        fields['is_active'] = bool_field(data, 'is_active', 'Active', required=False)
    return fields


def registration_input(data):
    return {
        'name': text_field(data, 'name', 'Name', max_len=100),
        'email': email_field(data),
        'password': password_field(data),
        'roll_number': roll_number_field(data),
        'program': text_field(data, 'program', 'Program', required=False, max_len=100),
        'phone': phone_field(data),
    }


def profile_input(data):
    fields = {
        'name': text_field(data, 'name', 'Name', max_len=100),
        'phone': phone_field(data),
        'program': text_field(data, 'program', 'Program', required=False, max_len=100),
        'designation': text_field(data, 'designation', 'Designation', required=False,
                                  max_len=100),
        'current_password': data.get('current_password') or '',
        'new_password': None,
    }
    if data.get('new_password'):
        fields['new_password'] = password_field(data, 'new_password', 'New password')
    return fields


def _times(data):
    fields = {
        'date': date_field(data, 'date', 'Date'),
        'start_time': time_field(data, 'start_time', 'Start time'),
        'end_time': time_field(data, 'end_time', 'End time'),
    }
    if fields['start_time'] >= fields['end_time']:
        raise ApiError('End time must be after start time.')
    return fields


def _place(data):
    venue = text_field(data, 'venue', 'Venue', required=False, max_len=200)
    link = url_field(data, 'meeting_link', 'Meeting link')
    if not venue and not link:
        raise ApiError('Enter a venue or a meeting link.')
    return {'venue': venue, 'meeting_link': link}


def slot_input(data):
    fields = _times(data)
    fields.update(_place(data))
    fields['capacity'] = int_field(data, 'capacity', 'Maximum student capacity', 1, 200)
    return fields


def reschedule_input(data):
    fields = _times(data)
    fields.update(_place(data))
    return fields
