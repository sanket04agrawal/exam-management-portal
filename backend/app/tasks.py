"""Background jobs run by the Celery worker (Redis is the message broker).

- send_daily_reminders  : scheduled daily (Celery beat), see CELERY['beat_schedule'] in config.py
- send_monthly_report   : scheduled on the 1st of every month
- export_history_csv    : started by a student from the dashboard (user-triggered async job)
- send_booking_email / send_result_emails : notifications queued by the API

Every task runs inside the Flask app context (see app/celery_app.py),
so the models and render_template work exactly as in a request.
"""
import csv
import logging
import os
from collections import defaultdict
from datetime import date, datetime, timedelta

from celery import shared_task
from flask import current_app, render_template

from app.extensions import db
from app.mailer import send_email, send_google_chat
from app.models import Booking, Evaluation, Slot, User
from app.services.report_service import monthly_stats, previous_month

log = logging.getLogger(__name__)


@shared_task(name='tasks.send_daily_reminders')
def send_daily_reminders():
    """Remind every student who has an examination today or tomorrow."""
    today = date.today()
    bookings = (Booking.query.join(Slot).options(*Booking.eager())
                .filter(Booking.status == 'Booked', Slot.status != 'Cancelled',
                        Slot.date >= today, Slot.date <= today + timedelta(days=1))
                .order_by(Slot.date, Slot.start_time).all())

    by_student = defaultdict(list)
    for booking in bookings:
        by_student[booking.student].append(booking)

    emailed, chat_messages = 0, 0
    for student, items in by_student.items():
        html = render_template('emails/reminder.html', student=student, bookings=items,
                               today=today)
        try:
            send_email(student.email, 'Reminder: your upcoming examination', html)
            emailed += 1
        except OSError as exc:
            log.warning('Reminder email to %s failed: %s', student.email, exc)

        lines = [f'*Exam reminder for {student.name}*']
        for b in items:
            lines.append(f'- {b.exam.name} ({b.exam.course.code}) on {b.slot.label} '
                         f'with {b.slot.examiner.name}. '
                         f'Instructions: {b.exam.instructions or "None"}')
        try:
            if send_google_chat('\n'.join(lines)):
                chat_messages += 1
        except OSError as exc:
            log.warning('Google Chat reminder failed: %s', exc)

    return {'students': len(by_student), 'emails_sent': emailed,
            'chat_messages': chat_messages}


@shared_task(name='tasks.send_monthly_report')
def send_monthly_report(year=None, month=None):
    """HTML report for the previous month, emailed to the admin (and saved to reports/)."""
    if year is None or month is None:
        year, month = previous_month()
    stats = monthly_stats(year, month)
    html = render_template('emails/monthly_report.html', **stats)

    folder = current_app.config['REPORT_FOLDER']
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f'monthly_report_{year}_{month:02d}.html')
    with open(path, 'w', encoding='utf-8') as file:
        file.write(html)

    admin = User.query.filter_by(role='admin').first()
    send_email(admin.email, f'Monthly Examination Report - {stats["month_label"]}', html)
    return {'month': stats['month_label'], 'saved_to': path}


@shared_task(name='tasks.export_history_csv')
def export_history_csv(student_id):
    """Write the student's examination history to a CSV file and alert them by email."""
    student = db.session.get(User, student_id)
    bookings = (Booking.query.join(Slot).options(*Booking.eager())
                .filter(Booking.student_id == student_id)
                .order_by(Slot.date.desc(), Slot.start_time.desc()).all())

    folder = current_app.config['EXPORT_FOLDER']
    os.makedirs(folder, exist_ok=True)
    filename = f'exam_history_{student_id}_{datetime.now():%Y%m%d_%H%M%S_%f}.csv'
    path = os.path.join(folder, filename)

    with open(path, 'w', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow(['Student ID', 'Roll Number', 'Student Name', 'Examination Name',
                         'Course', 'Examination Type', 'Examination Date', 'Time', 'Examiner',
                         'Marks Obtained', 'Maximum Marks', 'Booking Status'])
        for b in bookings:
            # Marks appear only after the admin has published the result
            marks = b.evaluation.total_marks if b.result_is_published() else ''
            writer.writerow([student.id, student.student_profile.roll_number, student.name,
                             b.exam.name, f'{b.exam.course.code} - {b.exam.course.name}',
                             b.exam.exam_type, b.slot.date.isoformat(),
                             f'{b.slot.start_time:%H:%M}-{b.slot.end_time:%H:%M}',
                             b.slot.examiner.name, marks, b.exam.max_marks, b.status])

    html = render_template('emails/export_ready.html', student=student, rows=len(bookings),
                           filename=filename)
    email_sent = True
    try:
        send_email(student.email, 'Your examination history export is ready', html,
                   attachment_path=path)
    except OSError as exc:
        email_sent = False
        log.warning('Export alert email failed: %s', exc)

    return {'student_id': student_id, 'file': filename, 'rows': len(bookings),
            'email_sent': email_sent}


@shared_task(name='tasks.send_booking_email')
def send_booking_email(booking_id, action):
    """action is 'booked', 'cancelled' or 'rescheduled'."""
    booking = db.session.get(Booking, booking_id)
    if booking is None:
        return 'booking not found'
    html = render_template('emails/booking.html', booking=booking, action=action)
    send_email(booking.student.email,
               f'Booking {action}: {booking.exam.name} ({booking.exam.course.code})', html)
    return f'{action} email sent to {booking.student.email}'


@shared_task(name='tasks.send_result_emails')
def send_result_emails(evaluation_ids):
    """Tell each student that their result has been published."""
    sent = 0
    for evaluation in Evaluation.query.filter(Evaluation.id.in_(evaluation_ids)).all():
        html = render_template('emails/result.html', evaluation=evaluation,
                               booking=evaluation.booking)
        try:
            send_email(evaluation.student.email,
                       f'Result published: {evaluation.booking.exam.name}', html)
            sent += 1
        except OSError as exc:
            log.warning('Result email failed: %s', exc)
    return {'emails_sent': sent}
