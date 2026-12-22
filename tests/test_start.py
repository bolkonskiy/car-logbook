"""Проверка изолированного старта и защиты существующих записей."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1]


class StartTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name).resolve()
        self.target = self.work / "Моя машина"
        self.template = self.work / "template"
        listing = Path("tools/template.sha256")
        files = [Path(row.split("  ", 1)[1]) for row in
                 (SOURCE / listing).read_text(encoding="utf-8").splitlines()]
        for rel in [*files, listing]:
            dest = self.template / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SOURCE / rel, dest)

    def launch(self, *options, fail=False):
        result = subprocess.run(
            [sys.executable, "-X", "utf8", "tools/start.py", str(self.target), *options],
            cwd=self.template, capture_output=True, encoding="utf-8", timeout=15)
        self.assertEqual(result.returncode, 2 if fail else 0, result.stderr)

    def test_isolated_copy(self):
        (self.template / "private").mkdir()
        (self.template / "private/book.pdf").touch()
        (self.template / "plans/extra.md").touch()
        self.launch()
        for rel in ["AGENTS.md", ".cursor/rules/spravki.mdc", "машина.md",
                    "private/books", "private/photos", "private/logs", "library/tools/search.py"]:
            self.assertTrue((self.target / rel).exists(), rel)
        for rel in [".git", "private/book.pdf", "plans/extra.md"]:
            self.assertFalse((self.target / rel).exists(), rel)
        entry = self.target / "машина.md"
        entry.write_text("Моя заметка", encoding="utf-8")
        self.launch(fail=True)
        self.assertEqual(entry.read_text(encoding="utf-8"), "Моя заметка")

    def test_modified_form(self):
        (self.template / "машина.md").write_text("Моя запись", encoding="utf-8")
        self.launch(fail=True)
        self.assertFalse(self.target.exists())

    def test_nested_directory(self):
        self.target = self.template / "new"
        self.launch(fail=True)
        self.assertFalse(self.target.exists())

    @unittest.skipUnless(shutil.which("git"), "Нужен Git")
    def test_git_is_local(self):
        self.launch("--git")
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=self.target, text=True)
        self.assertEqual(git("branch", "--show-current").strip(), "main")
        self.assertEqual(git("remote"), "")
        excluded = ["private/books/book.pdf", "private/note.md", "private/logs/scan.csv",
                    ".env", ".venv/info.md", "photo.png", "details.local.md", "library/manual.pdf"]
        self.assertEqual(set(git("check-ignore", "--", *excluded).splitlines()), set(excluded))
        git("add", "--", ".")
        staged = git("ls-files")
        self.assertIn("AGENTS.md", staged)
        self.assertIn("library/tools/search.py", staged)
        self.assertIn(".cursor/rules/spravki.mdc", staged)
