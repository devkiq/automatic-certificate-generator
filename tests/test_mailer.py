from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from certificate_generator.mailer import MailSettings, make_message, send_messages
from certificate_generator.models import InputError


class MailerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.file = Path(self.temp.name) / "cert.png"
        self.file.write_bytes(b"dummy attachment")
        self.settings = MailSettings("smtp.example.com", 465, "ssl", "sender@example.com", "secret-test", "Certificado", "Anexo.")

    def test_attachment_and_recipient(self):
        msg = make_message(self.settings, "a@example.com", [self.file])
        self.assertEqual(msg["To"], "a@example.com")
        self.assertEqual(next(msg.iter_attachments()).get_filename(), "cert.png")
        self.assertNotIn("secret-test", repr(self.settings))

    def test_reject_invalid_recipient(self):
        with self.assertRaises(InputError):
            make_message(self.settings, "a@example.com\nBcc: b@example.com", [self.file])

    def test_ssl_sends_only_through_mock(self):
        with patch("certificate_generator.mailer.smtplib.SMTP_SSL") as constructor:
            smtp = constructor.return_value.__enter__.return_value
            attempt = Mock()
            sent = Mock()
            send_messages(self.settings, [(2, "a@example.com", [self.file])], attempt, sent)
            smtp.login.assert_called_once_with("sender@example.com", "secret-test")
            smtp.send_message.assert_called_once()
            attempt.assert_called_once_with(2)
            sent.assert_called_once_with(2)
