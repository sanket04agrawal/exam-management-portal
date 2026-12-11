"""Starting background jobs on demand and checking their progress (Celery + Redis)."""
import logging
import os

from celery.result import AsyncResult
from flask import current_app

from app.services.notification_service import queue_task
from app.utils.errors import ApiError, not_found

log = logging.getLogger(__name__)

WORKER_DOWN = 'Could not reach the background worker. Is Redis running?'


def _jobs():
    from app.tasks import send_daily_reminders, send_monthly_report
    return {'reminders': send_daily_reminders, 'monthly-report': send_monthly_report}


def _read_result(task_id):
    """(state, result) of a Celery task. Raises 503 if the result store is unreachable."""
    try:
        result = AsyncResult(task_id)
        state = result.state
        return state, result.result if state in ('SUCCESS', 'FAILURE') else None
    except Exception as exc:
        log.warning('Could not read task %s: %s', task_id, exc)
        raise ApiError(WORKER_DOWN, 503)


def start_job(name):
    """Run a scheduled job right now (handy for the demo)."""
    jobs = _jobs()
    if name not in jobs:
        raise ApiError(f'Unknown job. Use one of: {", ".join(jobs)}.', 404)
    result = queue_task(jobs[name])
    if result is None:
        raise ApiError(WORKER_DOWN, 503)
    return result.id


def job_status(task_id):
    state, value = _read_result(task_id)
    data = {'state': state}
    if state == 'SUCCESS':
        data['result'] = value
    elif state == 'FAILURE':
        data['error'] = str(value)
    return data


# --------------------------------------------------------------------------- CSV export

def start_export(student):
    from app.tasks import export_history_csv
    result = queue_task(export_history_csv, student.id)
    if result is None:
        raise ApiError(WORKER_DOWN, 503)
    return result.id


def _owned_export(student, task_id):
    """The task's state and result, but only if it is this student's finished export."""
    state, value = _read_result(task_id)
    if state == 'SUCCESS' and not (isinstance(value, dict)
                                   and value.get('student_id') == student.id
                                   and 'file' in value):
        raise not_found('Export')  # someone else's export, or not an export at all
    return state, value


def export_status(student, task_id):
    state, value = _owned_export(student, task_id)
    data = {'state': state}
    if state == 'SUCCESS':
        data.update(value)
    elif state == 'FAILURE':
        data['error'] = 'The export failed. Please try again.'
    return data


def export_file(student, task_id):
    """(folder, filename) of a finished export of this student."""
    state, value = _owned_export(student, task_id)
    if state != 'SUCCESS':
        raise ApiError('The export is not ready yet.', 409)
    folder = current_app.config['EXPORT_FOLDER']
    filename = os.path.basename(value['file'])
    if not os.path.exists(os.path.join(folder, filename)):
        raise ApiError('The export file no longer exists. Please export again.', 404)
    return folder, filename
