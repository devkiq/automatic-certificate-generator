import json
from pathlib import Path
import tempfile
import unittest

from certificate_generator.models import (InputError, Participant, TemplateCatalog, clean_name,
                                          normalized, plan_certificates, slug, split_courses, validate_email)


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def model(self, filename):
        path = self.root / filename
        path.touch()
        return path

    def test_normalization(self):
        self.assertEqual(normalized("Gestão__de-Negócios"), "gestao de negocios")
        self.assertEqual(slug("../Pessoa: Exemplo"), "pessoa_exemplo")

    def test_invalid_names(self):
        for text in [None, "", "Test\nName", "x" * 161]:
            with self.subTest(text=text), self.assertRaises(InputError):
                clean_name(text)

    def test_email_validation(self):
        self.assertEqual(validate_email(" Exemplo@EXAMPLE.COM "), "Exemplo@example.com")
        self.assertIsNone(validate_email(None))
        for address in ["a@example.com\nBcc: evil@example.com", "a..b@example.com", "a@example", "@example.com", "a@-x.com", "a@x..com"]:
            with self.subTest(address=address), self.assertRaises(InputError):
                validate_email(address)

    def test_course_dedup(self):
        self.assertEqual(split_courses("Programação; programacao / Excel\nExcel"), ("Programação", "Excel"))

    def test_find_template_by_name(self):
        path = self.model("certificado_programacao.jpg")
        catalog = TemplateCatalog(self.root)
        self.assertEqual(catalog.resolve("Programação"), path.resolve())
        self.assertEqual(catalog.resolve(path.name), path.resolve())

    def test_ambiguous_models(self):
        self.model("programacao.jpg")
        self.model("programacao.png")
        with self.assertRaises(InputError):
            TemplateCatalog(self.root).resolve("Programação")

    def test_explicit_mapping(self):
        image = self.model("progr.jpg")
        config = self.root / "map.json"
        config.write_text(json.dumps({"Lógica de Programação": image.name}), encoding="utf-8")
        self.assertEqual(TemplateCatalog(self.root, config).resolve("Logica de Programacao"), image.resolve())

    def test_no_path_traversal(self):
        self.model("modelo.jpg")
        catalog = TemplateCatalog(self.root)
        for filename in ["../modelo.jpg", "..\\modelo.jpg", "C:\\modelo.jpg"]:
            with self.subTest(filename=filename), self.assertRaises(InputError):
                catalog.exact(filename)

    def test_duplicate_mapping_keys(self):
        self.model("modelo.jpg")
        path = self.root / "map.json"
        path.write_text('{"curso":"modelo.jpg", "curso":"modelo.jpg"}', encoding="utf-8")
        with self.assertRaises(InputError):
            TemplateCatalog(self.root, path)

    def test_plan_deduplicates_and_reports_missing(self):
        self.model("programacao.jpg")
        people = [Participant(2, "Nome", "a@example.com", ("Programação", "Outro")),
                  Participant(3, "Nome", "a@example.com", ("programacao",))]
        plan, errors, duplicates = plan_certificates(people, TemplateCatalog(self.root))
        self.assertEqual(len(plan), 1)
        self.assertEqual(duplicates, 1)
        self.assertEqual(errors[0][0], 2)


if __name__ == "__main__":
    unittest.main()
