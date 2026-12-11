"""Sending emails (SMTP) and Google Chat messages (webhook).

Locally, Mailpit (or MailHog) listens on localhost:1025 and shows every
email in its web inbox at http://localhost:8025, so nothing is really sent.
With MAIL_SUPPRESS_SEND=True (used by the tests) emails are only kept in
app.extensions['mail_outbox'].
"""
import json
import os
import smtplib
import ssl
import urllib.request
from email.message import EmailMessage

from flask import current_app


def send_email(to, subject, html, attachment_path=None):
    msg = EmailMessage()
    msg['From'] = current_app.config['MAIL_SENDER']
    msg['To'] = to
    msg['Subject'] = subject
    msg.set_content('Please open this email in an HTML-capable email client.')
    msg.add_alternative(html, subtype='html')

    if attachment_path:
        with open(attachment_path, 'rb') as file:
            msg.add_attachment(file.read(), maintype='text', subtype='csv',
                               filename=os.path.basename(attachment_path))

    if current_app.config.get('MAIL_SUPPRESS_SEND'):
        current_app.extensions.setdefault('mail_outbox', []).append(msg)
        return

    with smtp_connection() as server:
        server.send_message(msg)


def smtp_connection():
    """Open an SMTP connection using the MAIL_* settings.
    - Mailpit (default): plain connection, no login
    - MAIL_USE_SSL=true: encrypted from the start (usually port 465)
    - MAIL_USE_TLS=true: plain connection upgraded with STARTTLS (usually port 587)
    - MAIL_USERNAME set: log in (for Gmail use an App Password, not the normal password)
    Errors (wrong password, server unreachable ...) are smtplib/OSError exceptions,
    which the Celery tasks catch and log."""
    config = current_app.config
    host, port = config['MAIL_SERVER'], config['MAIL_PORT']
    if config.get('MAIL_USE_SSL'):
        server = smtplib.SMTP_SSL(host, port, timeout=10, context=ssl.create_default_context())
    else:
        server = smtplib.SMTP(host, port, timeout=10)
    try:
        if config.get('MAIL_USE_TLS') and not config.get('MAIL_USE_SSL'):
            server.starttls(context=ssl.create_default_context())
        if config.get('MAIL_USERNAME'):
            server.login(config['MAIL_USERNAME'], config.get('MAIL_PASSWORD', ''))
    except Exception:
        server.close()
        raise
    return server


def send_google_chat(text):
    """Post a message to a Google Chat space. Skipped when no webhook URL is configured."""
    url = current_app.config.get('GCHAT_WEBHOOK_URL')
    if not url:
        return False
    request = urllib.request.Request(
        url, data=json.dumps({'text': text}).encode('utf-8'),
        headers={'Content-Type': 'application/json; charset=UTF-8'}, method='POST')
    with urllib.request.urlopen(request, timeout=10):
        return True
