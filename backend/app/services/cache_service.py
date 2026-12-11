"""Redis caching for data that many students read again and again.

cache.memoize() stores the function's return value in Redis, keyed by the
function name + its arguments. The next call with the same arguments returns
the stored copy without touching SQLite, until the timeout (expiry) runs out
or the entry is deleted by clear_exam_cache() because the data changed.

If Redis is down, every read falls back to SQLite and every delete is skipped,
so the API keeps working (just without the speed-up).
"""
import logging

from sqlalchemy.orm import joinedload, selectinload

from app.extensions import cache, db
from app.models import Course, Examination, Slot

log = logging.getLogger(__name__)

EXAM_TIMEOUT = 300       # 5 minutes  - examination details and the list of exams
SCHEDULE_TIMEOUT = 120   # 2 minutes  - slots change when students book, so keep it short
RUBRIC_TIMEOUT = 600     # 10 minutes - rubrics rarely change


# ---------- loaders: read straight from SQLite ----------

def _load_visible_exams():
    """Every examination students may see (not Draft, course active)."""
    exams = (Examination.query.join(Course)
             .options(joinedload(Examination.course), selectinload(Examination.examiners),
                      selectinload(Examination.rubrics))
             .filter(Examination.status != 'Draft', Course.status == 'Active')
             .order_by(Examination.booking_start.desc()).all())
    return [exam.to_dict() for exam in exams]


def _load_exam_details(exam_id):
    exam = db.session.get(Examination, exam_id)
    return exam.to_dict() if exam else None


def _load_exam_schedule(exam_id):
    """The examination schedule: all slots that are not cancelled."""
    slots = (Slot.query.options(*Slot.eager())
             .filter(Slot.exam_id == exam_id, Slot.status != 'Cancelled')
             .order_by(Slot.date, Slot.start_time).all())
    return [slot.to_dict() for slot in slots]


def _load_exam_rubrics(exam_id):
    exam = db.session.get(Examination, exam_id)
    return [rubric.to_dict() for rubric in exam.rubrics] if exam else []


# ---------- cached versions (Redis) ----------

@cache.memoize(timeout=EXAM_TIMEOUT)
def _cached_visible_exams():
    return _load_visible_exams()


@cache.memoize(timeout=EXAM_TIMEOUT)
def _cached_exam_details(exam_id):
    return _load_exam_details(exam_id)


@cache.memoize(timeout=SCHEDULE_TIMEOUT)
def _cached_exam_schedule(exam_id):
    return _load_exam_schedule(exam_id)


@cache.memoize(timeout=RUBRIC_TIMEOUT)
def _cached_exam_rubrics(exam_id):
    return _load_exam_rubrics(exam_id)


def _read(cached_fn, loader, *args):
    try:
        return cached_fn(*args)
    except Exception as exc:  # Redis unavailable -> read from the database
        log.warning('Cache unavailable (%s); reading from the database.', exc)
        return loader(*args)


# ---------- public API used by the services ----------

def visible_exams():
    return _read(_cached_visible_exams, _load_visible_exams)


def exam_details(exam_id):
    return _read(_cached_exam_details, _load_exam_details, exam_id)


def exam_schedule(exam_id):
    return _read(_cached_exam_schedule, _load_exam_schedule, exam_id)


def exam_rubrics(exam_id):
    return _read(_cached_exam_rubrics, _load_exam_rubrics, exam_id)


def _delete(fn, *args):
    try:
        cache.delete_memoized(fn, *args)
    except Exception as exc:
        log.warning('Could not clear cache entry %s%s: %s', getattr(fn, '__name__', fn), args, exc)


def clear_exam_cache(exam_id=None):
    """Call after any change to an examination, its slots, bookings or rubrics."""
    _delete(_cached_visible_exams)
    if exam_id is not None:
        _delete(_cached_exam_details, exam_id)
        _delete(_cached_exam_schedule, exam_id)
        _delete(_cached_exam_rubrics, exam_id)


def clear_all_exam_cache():
    """Call when something shared by many examinations changes
    (a course's name/status or an examiner's name)."""
    for fn in (_cached_visible_exams, _cached_exam_details, _cached_exam_schedule,
               _cached_exam_rubrics):
        _delete(fn)


def clear_everything():
    try:
        cache.clear()
    except Exception as exc:
        log.warning('Could not clear the cache: %s', exc)
