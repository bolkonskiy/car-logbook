"""Проверка команд на временной копии с вымышленными данными."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import pymupdf
except ImportError:
    pymupdf = None


class ToolsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "journal"
        source = Path(__file__).resolve().parents[1] / "library/tools"
        shutil.copytree(source, self.root / "library/tools")
        self.pdf = self.root / "private/books/parts manual.pdf"

    def command(self, tool, *args, error=False, minimal=False):
        result = subprocess.run(
            [sys.executable, "-X", "utf8", *(["-E", "-S"] if minimal else []),
             f"library/tools/{tool}.py", *args],
            cwd=self.root, capture_output=True, encoding="utf-8", timeout=30,
        )
        self.assertEqual(result.returncode, 2 if error else 0, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout.strip()

    def note(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def link(self, path, source):
        try:
            path.symlink_to(source, target_is_directory=source.is_dir())
        except OSError as exc:
            self.skipTest(f"Нет прав на создание ссылок: {exc}")

    def test_search_without_index(self):
        names = ["машина.md", "OPEN.md", "problems/lights/a.md", "plans/b.md",
                 "logbook/c.md", "atlas/d.md", "diagnostika/e.TXT", "spravki/f.md",
                 "library/posts/article.md", "private/заметки.txt"]
        for name in names + ["plans/ШАБЛОН.md", "problems/template.md", "examples/a.md",
                             "private/.hidden/a.md", "library/tools/manual.txt"]:
            self.note(name, "Запись\nРазъём D-42 (левый)\n")
        self.note("library/INDEX.md", 'python3 library/tools/search.py "разъём D-42"')
        result = self.command("search", "d-42 разъем", minimal=True)
        self.assertNotIn("library/INDEX.md", result)
        self.assertEqual(result.count(":2\n"), len(names))
        for name in names:
            self.assertIn(name + ":2", result)
        self.assertEqual(self.command("search", "D-42", "--limit", "2").count(":2\n"), 2)
        self.command("search", " ", error=True)
        self.command("search", "D-42", "--limit", "0", error=True)
        self.assertFalse((self.root / "private/.index").exists())

    def test_external_links(self):
        external = self.note("../elsewhere/note.md", "SecretData")
        self.link(self.root / "library/other", external.parent)
        self.link(self.root / "машина.md", external)
        self.assertNotIn("SecretData", self.command("search", "SecretData"))
        self.link(self.root / "private", external.parent)
        self.command("index_pdf", error=True)
        self.assertFalse((external.parent / ".index").exists())

    def book(self):
        self.pdf.parent.mkdir(parents=True, exist_ok=True)
        with pymupdf.open() as doc:
            for title in ("cover", "PUMP\nB-17"):
                doc.new_page(width=200, height=150).insert_text((20, 35), title)
            doc.save(str(self.pdf))

    def test_optional_dependency(self):
        self.command("index_pdf", error=True, minimal=True)
        self.assertFalse((self.root / "private/.index").exists())

    @unittest.skipUnless(pymupdf, "Требуется PyMuPDF")
    def test_book(self):
        self.book()
        self.command("index_pdf")
        self.assertTrue((self.root / "private/.index/pdf.jsonl").is_file())
        result = self.command("search", "b-17 pump", minimal=True)
        self.assertIn("private/books/parts manual.pdf · PDF с. 2", result)
        for crop, size in [((), (400, 300)), (("--crop", "1", "5", "101", "65"), (200, 120))]:
            out = Path(self.command("excerpt", self.pdf, "2", *crop))
            self.assertEqual(out.parent, Path("private/excerpts"))
            image = pymupdf.Pixmap(str(self.root / out))
            self.assertEqual((image.width, image.height), size)
        self.command("excerpt", self.pdf, "0", error=True)
        self.command("excerpt", self.pdf, "3", error=True)
        self.command("excerpt", self.pdf, "1", "--crop", "0", "0", "500", "100", error=True)
        index = self.root / "private/.index/pdf.jsonl"
        full = index.read_bytes()
        broken = self.note("private/books/unreadable.pdf", "")
        self.command("index_pdf", error=True)
        self.assertEqual(full, index.read_bytes())
        broken.unlink()
        self.pdf.unlink()
        self.assertNotIn("B-17", self.command("search", "pump"))

    @unittest.skipUnless(pymupdf, "Требуется PyMuPDF")
    def test_no_external_pdf_or_output(self):
        self.book()
        external = self.root.parent / "outside.pdf"
        shutil.copyfile(self.pdf, external)
        link = self.root / "library/book.pdf"
        self.link(link, external)
        self.command("index_pdf")
        self.assertNotIn("book.pdf", self.command("search", "pump"))
        for path in (link, external, "../outside.pdf"):
            self.command("excerpt", path, "1", error=True)
        self.link(self.root / "private/excerpts", external.parent)
        self.command("excerpt", self.pdf, "2", error=True)
        self.assertFalse(list(external.parent.glob("*.png")))


if __name__ == "__main__":
    unittest.main()
