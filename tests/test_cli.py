from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from certificate_generator.cli import main
from certificate_generator.models import Participant


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.models = self.root / "models"
        self.models.mkdir()
        (self.models / "curso.jpg").touch()
        self.output = self.root / "output"
        self.args = ["--templates", str(self.models), "--output", str(self.output)]
        self.people = [Participant(2, "Teste", "test@example.com", ("Curso",))]

    def execute(self, *args, error=False, reject=False):
        def fake_render(certificate, layout, path, index):
            if error:
                raise OSError("fake failure")
            result = path / "cert.png"
            result.write_bytes(b"fake")
            return result

        with patch("certificate_generator.cli.Layout.validate"), \
             patch("certificate_generator.cli.validate_template"), \
             patch("certificate_generator.cli.load_participants", return_value=(self.people, [])), \
             patch("certificate_generator.cli.render_certificate", side_effect=fake_render) as render, \
             patch("certificate_generator.cli.load_settings") as settings, \
             patch("certificate_generator.cli.send_messages") as send, \
             patch("builtins.input", return_value="NAO" if reject else "ENVIAR") as confirm, \
             redirect_stdout(StringIO()):
            code = main(self.args + list(args))
        return code, render, settings, send, confirm

    def test_default_never_sends(self):
        code, render, settings, send, confirm = self.execute()
        self.assertEqual(code, 0)
        render.assert_called_once()
        settings.assert_not_called()
        send.assert_not_called()
        confirm.assert_not_called()

    def test_dry_run_creates_nothing(self):
        code, render, settings, send, confirm = self.execute("--dry-run")
        self.assertEqual(code, 0)
        self.assertFalse(self.output.exists())
        render.assert_not_called()
        send.assert_not_called()

    def test_send_requires_confirmation(self):
        code, _, _, send, confirm = self.execute("--send-email", reject=True)
        self.assertEqual(code, 0)
        confirm.assert_called_once()
        send.assert_not_called()

    def test_explicit_confirmation(self):
        code, _, _, send, confirm = self.execute("--send-email")
        self.assertEqual(code, 0)
        confirm.assert_called_once()
        send.assert_called_once()

    def test_generation_error_blocks_email(self):
        code, _, _, send, confirm = self.execute("--send-email", error=True)
        self.assertEqual(code, 2)
        send.assert_not_called()
        confirm.assert_not_called()

    def test_missing_model_blocks_all_generation(self):
        self.people = [Participant(2, "Teste", None, ("Curso", "Outro"))]
        code, render, _, send, _ = self.execute()
        self.assertEqual(code, 2)
        render.assert_not_called()
        send.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_runs_use_different_folders(self):
        self.execute()
        self.execute()
        self.assertEqual(len(list(self.output.iterdir())), 2)

    def test_custom_templates_ignore_default_mapping(self):
        (self.root / "modelos.json").write_text('{"curso":"arquivo_inexistente.jpg"}', encoding="utf-8")
        with patch("certificate_generator.cli.ROOT", self.root):
            code, render, _, send, _ = self.execute("--dry-run")
        self.assertEqual(code, 0)
        render.assert_not_called()
        send.assert_not_called()
