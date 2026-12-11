"""Queue background notifications (Celery). A notification that cannot be queued
(e.g. Redis is down) must never undo or break the action that triggered it,
so failures are only logged."""
import logging

log = logging.getLogger(__name__)


def queue_task(task, *args):
    try:
        return task.delay(*args)
    except Exception as exc:  # broker (Redis) not reachable
        log.warning('Could not queue %s: %s', task.name, exc)
        return None


def booking_changed(booking_id, action):
    """action is 'booked', 'cancelled' or 'rescheduled'."""
    from app.tasks import send_booking_email
    return queue_task(send_booking_email, booking_id, action)


def results_published(evaluation_ids):
    from app.tasks import send_result_emails
    return queue_task(send_result_emails, evaluation_ids)
