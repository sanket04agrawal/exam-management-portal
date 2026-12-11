"""Courses: list, create, update, delete."""
from sqlalchemy import or_
from sqlalchemy.orm import selectinload

from app.extensions import db
from app.models import Course
from app.services import cache_service
from app.utils.errors import ApiError, conflict, not_found
from app.utils.pagination import apply_sort, paginate
from app.utils.validators import like

SORTS = {'code': Course.code, 'name': Course.name, 'created_at': Course.created_at}


def get_course(course_id):
    course = db.session.get(Course, course_id)
    if course is None:
        raise not_found('Course')
    return course


def list_courses(q='', status=''):
    query = Course.query.options(selectinload(Course.exams))
    if q:
        query = query.filter(or_(Course.code.ilike(like(q), escape='\\'),
                                 Course.name.ilike(like(q), escape='\\')))
    if status:
        query = query.filter(Course.status == status)
    return paginate(apply_sort(query, SORTS, 'code'))


def active_courses():
    return Course.query.filter_by(status='Active').order_by(Course.code).all()


def _apply(course, fields):
    duplicate = Course.query.filter(Course.code == fields['code'],
                                    Course.id != (course.id or 0)).first()
    if duplicate:
        raise conflict(f'Course code {fields["code"]} already exists.')
    for key, value in fields.items():
        setattr(course, key, value)


def create_course(fields):
    course = Course()
    _apply(course, fields)
    db.session.add(course)
    db.session.commit()
    cache_service.clear_exam_cache()
    return course


def update_course(course_id, fields):
    course = get_course(course_id)
    _apply(course, fields)
    db.session.commit()
    # The course name/status is part of every cached examination of this course
    cache_service.clear_all_exam_cache()
    return course


def delete_course(course_id):
    course = get_course(course_id)
    if course.exams:
        raise ApiError('This course has examinations, so it cannot be deleted. '
                       'Mark it Inactive instead.', 409)
    db.session.delete(course)
    db.session.commit()
    cache_service.clear_exam_cache()
