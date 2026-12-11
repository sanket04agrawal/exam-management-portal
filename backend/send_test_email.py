"""Send one test email with the MAIL_* settings from backend/.env.

    cd backend
    python send_test_email.py you@example.com

Use it to check SMTP credentials before relying on the app's emails.
"""
import smtplib
import sys

from app import create_app
from app.mailer import send_email

if len(sys.argv) != 2:
    sys.exit('Usage: python send_test_email.py you@example.com')

app = create_app()
with app.app_context():
    cfg = app.config
    print(f"Server: {cfg['MAIL_SERVER']}:{cfg['MAIL_PORT']}  TLS={cfg['MAIL_USE_TLS']}  "
          f"SSL={cfg['MAIL_USE_SSL']}  login={'yes' if cfg['MAIL_USERNAME'] else 'no'}")
    print(f"From:   {cfg['MAIL_SENDER']}")
    try:
        send_email(sys.argv[1], 'Examination Portal - test email',
                   '<p>Your SMTP settings work. Emails from the portal will arrive like this.</p>')
    except smtplib.SMTPAuthenticationError:
        sys.exit('FAILED: the server rejected MAIL_USERNAME / MAIL_PASSWORD. '
                 'For Gmail, use an App Password (needs 2-Step Verification).')
    except (smtplib.SMTPException, OSError) as exc:
        sys.exit(f'FAILED: {exc.__class__.__name__}: {exc}')
    print(f'Sent to {sys.argv[1]}.')
