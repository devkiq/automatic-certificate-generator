from pathlib import Path
import tempfile
import unittest

from certificate_generator.models import Certificate, InputError, Participant
from certificate_generator.render import Layout, load_font, render_certificate, validate_glyphs, validate_template
from certificate_generator.workbook import load_participants

try:
    from openpyxl import Workbook
except ImportError:
    Workbook = None
try:
    from PIL import Image
except ImportError:
    Image = None


@unittest.skipUnless(Workbook, "openpyxl não disponível")
class WorkbookTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "alunos.xlsx"

    def write(self, rows):
        book = Workbook()
        for row in rows:
            book.active.append(row)
        book.save(self.path)
        book.close()

    def test_dynamic_headers_optional_email(self):
        self.write([["Curso", "Nome"], ["Curso1", "Teste"]])
        people, errors = load_participants(self.path)
        self.assertEqual(len(people), 1)
        self.assertEqual(errors, [])
        self.assertIsNone(people[0].email)

    def test_missing_email_blocks_send(self):
        self.write([["Nome", "Curso"], ["Teste", "Curso1"]])
        people, errors = load_participants(self.path, require_email=True)
        self.assertEqual(people, [])
        self.assertEqual(errors[0][0], 2)

    def test_legacy_and_formula_rejection(self):
        self.write([["id", "x", "y", "z"], [1, "Teste", "Curso1", "a@example.com"], [2, "=1+1", "Curso1", None]])
        people, errors = load_participants(self.path, legacy=True)
        self.assertEqual(len(people), 1)
        self.assertEqual(errors[0][0], 3)


@unittest.skipUnless(Image, "Pillow não disponível")
class ImageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.template = self.root / "modelo.png"
        with Image.new("RGB", (1200, 800), "white") as image:
            image.save(self.template)

    def test_render_and_no_overwrite(self):
        person = Participant(2, "Nome Exemplo", None, ("Curso",))
        item = Certificate(person, "Curso", self.template)
        layout = Layout()
        layout.validate()
        validate_template(self.template)
        result = render_certificate(item, layout, self.root, 1)
        with Image.open(result) as image:
            self.assertEqual(image.size, (1200, 800))
            self.assertNotEqual(image.getextrema(), ((255, 255),) * 3)
        with self.assertRaises(FileExistsError):
            render_certificate(item, layout, self.root, 1)

    def test_corrupt_image(self):
        self.template.write_bytes(b"bad image")
        with self.assertRaises(InputError):
            validate_template(self.template)

    def test_portuguese_accents_supported(self):
        font = load_font(Layout(), 80)
        validate_glyphs(font, "João Gonçalves ÁÉÍÓÚ Ç ãõ")
        person = Participant(2, "João Gonçalves", None, ("Curso",))
        path = render_certificate(Certificate(person, "Curso", self.template), Layout(), self.root, 1)
        self.assertTrue(path.is_file())
