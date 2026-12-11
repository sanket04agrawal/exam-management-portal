"""SMTP connection modes, tested with a fake smtplib (no real email is sent)."""
from unittest import mock

from app import mailer
from tests.base import ApiTestCase


class MailerTests(ApiTestCase):
    def send(self, **settings):
        config = {'MAIL_SUPPRESS_SEND': False, 'MAIL_SERVER': 'smtp.example.com',
                  'MAIL_USERNAME': '', 'MAIL_PASSWORD': '', 'MAIL_USE_TLS': False,
                  'MAIL_USE_SSL': False}
        config.update(settings)
        self.app.config.update(config)
        with mock.patch.object(mailer.smtplib, 'SMTP') as smtp, \
                mock.patch.object(mailer.smtplib, 'SMTP_SSL') as smtp_ssl:
            for fake in (smtp, smtp_ssl):  # like smtplib: `with server:` gives back the server
                fake.return_value.__enter__.return_value = fake.return_value
            mailer.send_email('student@example.com', 'Hello', '<p>Hi</p>')
        return smtp, smtp_ssl

    def test_plain_connection_without_login(self):  # Mailpit
        smtp, smtp_ssl = self.send(MAIL_PORT=1025)
        server = smtp.return_value
        server.starttls.assert_not_called()
        server.login.assert_not_called()
        server.send_message.assert_called_once()
        smtp_ssl.assert_not_called()

    def test_starttls_and_login(self):  # e.g. Gmail on port 587
        smtp, _ = self.send(MAIL_PORT=587, MAIL_USE_TLS=True, MAIL_USERNAME='me@example.com',
                            MAIL_PASSWORD='app-password')
        server = smtp.return_value
        server.starttls.assert_called_once()
        server.login.assert_called_once_with('me@example.com', 'app-password')
        server.send_message.assert_called_once()

    def test_ssl_and_login(self):  # port 465
        smtp, smtp_ssl = self.send(MAIL_PORT=465, MAIL_USE_SSL=True,
                                   MAIL_USERNAME='me@example.com', MAIL_PASSWORD='pw')
        smtp.assert_not_called()
        smtp_ssl.return_value.login.assert_called_once_with('me@example.com', 'pw')
        smtp_ssl.return_value.send_message.assert_called_once()

    def test_wrong_password_closes_the_connection_and_raises(self):
        import smtplib
        self.app.config.update(MAIL_SUPPRESS_SEND=False, MAIL_USE_TLS=True,
                               MAIL_USERNAME='me@example.com', MAIL_PASSWORD='bad')
        with mock.patch.object(mailer.smtplib, 'SMTP') as smtp:
            smtp.return_value.login.side_effect = smtplib.SMTPAuthenticationError(535, b'bad')
            with self.assertRaises(OSError):  # the Celery tasks catch OSError and log it
                mailer.send_email('student@example.com', 'Hello', '<p>Hi</p>')
            smtp.return_value.close.assert_called_once()
