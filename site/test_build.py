"""Exercise the builder with private copies of the fictional project."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent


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
            "noa": {"name": "Noa Brook", "line": "brook", "documents": [],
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
