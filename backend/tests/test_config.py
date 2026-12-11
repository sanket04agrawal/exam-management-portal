"""The hand-written .env reader."""
import os
import tempfile
import unittest

from app.config import read_env_file


class EnvFileTests(unittest.TestCase):
    def read(self, text):
        fd, path = tempfile.mkstemp(suffix='.env')
        with os.fdopen(fd, 'w') as f:
            f.write(text)
        try:
            return read_env_file(path)
        finally:
            os.remove(path)

    def test_last_duplicate_wins_and_is_reported(self):
        values, duplicates = self.read(
            'MAIL_SERVER=localhost\nMAIL_PORT=1025\n# comment\n\nMAIL_SERVER=smtp.gmail.com\n'
            'MAIL_PORT=587\n')
        self.assertEqual(values['MAIL_SERVER'], 'smtp.gmail.com')
        self.assertEqual(values['MAIL_PORT'], '587')
        self.assertEqual(duplicates, ['MAIL_SERVER', 'MAIL_PORT'])

    def test_quotes_spaces_and_equals_in_values(self):
        values, duplicates = self.read(
            'A = "quoted value"\nB=\'single\'\nMAIL_SENDER=Examination Portal <a@b.com>\nURL=x=y\n')
        self.assertEqual(values, {'A': 'quoted value', 'B': 'single',
                                  'MAIL_SENDER': 'Examination Portal <a@b.com>', 'URL': 'x=y'})
        self.assertEqual(duplicates, [])

    def test_missing_file(self):
        self.assertEqual(read_env_file('/no/such/file.env'), ({}, []))
