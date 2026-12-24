"""Exercise the builder with private copies of the fictional project."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import privacy
from trees import relationships


class SiteTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        shutil.copytree(HERE.parent / "examples/fictional-family", self.root,
                        ignore=shutil.ignore_patterns("build"))
        self.site = self.root / "build/family-site"
        self.exhibits = self.root / "data/exhibits"

    def build(self, *args, error=None):
        proc = subprocess.run([sys.executable, HERE / "build.py", self.root, *args],
                              capture_output=True, text=True)
        if error:
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn(error, proc.stderr)
        else:
            self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_example(self):
        self.build()
        self.assertIn('href="he/noa.html"', (self.site / "noa.html").read_text())
        hebrew = (self.site / "he/noa.html").read_text()
        self.assertIn('lang="he" dir="rtl"', hebrew)
        self.assertIn('href="../noa.html"', hebrew)
        self.assertIn("נועה כותבת הביתה מפריז", hebrew)

    def test_single_person_without_records(self):
        (self.root / "places.json").unlink()
        (self.root / "collection.json").write_text(json.dumps({
            "lines": {"brook": {"name": "Brook"}}, "roots": ["noa"]
        }))
        (self.root / "people.json").write_text(json.dumps({
            "noa": {"name": "Noa Brook", "line": "brook", "documents": [], "living": False,
                    "nameLevel": "unresolved",
                    "aliases": [{"name": "Noa Bell", "level": "disproven"}]}
        }))
        self.build()
        self.assertIn("Unresolved surname", (self.site / "noa.html").read_text())
        self.assertIn("הופרך", (self.site / "he/noa.html").read_text())
        self.assertIn("No records to show", (self.site / "documents.html").read_text())

    def test_only_reviewed_records(self):
        (self.root / "places.json").unlink()
        shutil.rmtree(self.root / "he")
        (self.exhibits / "unused").mkdir()
        (self.exhibits / "unused/exhibit.json").write_text("unreviewed")
        for record, status in [("1948-letter", "disproven"), ("1919-postcard", "unresolved")]:
            path = self.exhibits / record / "exhibit.json"
            data = json.loads(path.read_text())
            data.update(status=status, citation="Excluded citation")
            path.write_text(json.dumps(data))
        self.build()
        for folder in (self.site, self.site / "he"):
            catalogue = (folder / "documents.html").read_text()
            self.assertIn("1927-birth", catalogue)
            self.assertNotIn("Excluded citation", catalogue)
            self.assertNotIn("1948-letter", catalogue)
            self.assertNotIn("1919-postcard", catalogue)

    def pages(self):
        return "".join(p.read_text() for p in self.site.rglob("*.html"))

    def edit_people(self, **changes):
        path = self.root / "people.json"
        people = json.loads(path.read_text())
        for key, change in changes.items():
            people[key].update(change)
        path.write_text(json.dumps(people))

    def test_living_people_show_only_a_name(self):
        self.edit_people(tal={"documents": ["1948-letter"], "maiden": "Secretmaiden",
                              "aliases": [{"name": "Secretalias"}]})
        self.build()
        self.assertIn("Tal Brook", (self.site / "tal.html").read_text())
        self.assertIn("left out for privacy", (self.site / "tal.html").read_text())
        pages = self.pages()
        for detail in ("1958", "Secretmaiden", "Secretalias", "1948-letter", "small garden"):
            self.assertNotIn(detail, pages)
        self.assertIn("1927-birth", pages)
        self.build("--include-living")
        for detail in ("1958", "Secretmaiden", "Secretalias", "1948-letter"):
            self.assertIn(detail, self.pages())

    def test_record_that_names_a_living_person(self):
        path = self.exhibits / "1948-letter/exhibit.json"
        data = json.loads(path.read_text())
        data["people"].append("Tal Brook")
        path.write_text(json.dumps(data))
        self.build()
        self.assertNotIn("1948-letter", self.pages())
        # A dead relative with the same name keeps the record.
        self.edit_people(lila={"name": "Tal Brook"})
        self.build()
        self.assertIn("1948-letter", self.pages())

    def test_media_and_failed_rebuild(self):
        path = self.exhibits / "1948-letter/exhibit.json"
        data = json.loads(path.read_text())
        data.update(images=["letter copy.pdf"], title="A </script> tag")
        path.write_text(json.dumps(data))
        media = path.with_name("letter copy.pdf")
        media.write_bytes(b"test fixture")
        self.build()
        self.assertEqual((self.site / "media/1948-letter-1.pdf").read_bytes(), media.read_bytes())
        self.build("--project-media")
        catalogue = self.site / "documents.html"
        saved = catalogue.read_text()
        self.assertIn("../../data/exhibits/1948-letter/letter%20copy.pdf", saved)
        self.assertNotIn("A </script> tag", saved)
        outside = self.root.parent / "other.pdf"
        media.rename(outside)
        media.symlink_to(outside)
        self.build("--project-media", error="Unsupported media")
        self.assertEqual(catalogue.read_text(), saved)

    def test_protect_unrelated_files(self):
        self.site.mkdir(parents=True)
        original = self.site / "index.html"
        original.write_text("Keep me")
        self.build(error="Only a previous family site build can be replaced")
        self.assertEqual(original.read_text(), "Keep me")
        self.build("--output", self.root, error="Choose a separate output directory")


class LivingTests(unittest.TestCase):
    def living(self, people):
        for person in people.values():
            person.update(name="A", documents=[])
        return privacy.possibly_living(people, relationships(people))

    def test_dates(self):
        for text in ("1927–2011", "3 May 1927 - 4 June 2011", "Died 1949", "b. 1950, d. 1990", "Born 1870",
                     "c. 1930 – after 1980"):
            self.assertFalse(self.living({"a": {"dates": text}}), text)
        for text in ("", "Born 1958", "b. 1950–1955", "1950–", "Born after 1890", "1958-03-12", "Married 1975"):
            self.assertTrue(self.living({"a": {"dates": text}}), text)

    def test_explicit_value_wins(self):
        self.assertTrue(self.living({"a": {"dates": "1927–2011", "living": True}}))
        self.assertFalse(self.living({"a": {"dates": "Born 1958", "living": False}}))

    def test_undated_person_in_an_old_record(self):
        for dates, record, expected in (("", "1845", False), ("", "1890–1950", True), ("Born 1958", "1845", True)):
            people = {"a": {"name": "A", "dates": dates, "documents": ["r"]}}
            self.assertEqual(bool(privacy.possibly_living(people, relationships(people), (), {"r": record})), expected)
        people = {"a": {"name": "A", "documents": ["r"], "documentLevels": {"r": "unresolved"}}}
        self.assertTrue(privacy.possibly_living(people, relationships(people), (), {"r": "1845"}))

    def test_undated_ancestors(self):
        parent = {"family": [{"role": "mother", "person": "b"}]}
        self.assertEqual(self.living({"a": parent | {"dates": "Born 1920"}, "b": {}}), {"a"})
        self.assertEqual(self.living({"a": parent | {"dates": "Born 1958"}, "b": {}}), {"a", "b"})
