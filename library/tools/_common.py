"""Границы поиска и локальное хранилище бортжурнала."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[2]
FOLDERS = ("problems", "plans", "logbook", "atlas", "diagnostika", "spravki", "library", "private")
INDEX = ROOT / "private/.index/pdf.jsonl"


def local(path):
    """Проверять путь до чтения или создания, включая промежуточные каталоги."""
    path = ROOT / path
    if not path.is_relative_to(ROOT) or ".." in path.parts:
        raise ValueError(f"За пределами бортжурнала: {path}")
    if path.is_symlink() or path.resolve() != path:
        raise ValueError(f"Путь через ссылку: {path}")
    return path


def documents(suffixes):
    def visit(path):
        if path.name.startswith(".") or path.is_symlink() or path == ROOT / "library/tools":
            return
        if path.name.casefold() in {"templates", "шаблоны", "__pycache__", "node_modules"}:
            return
        if path.resolve() != path:
            return
        if path.is_dir():
            for child in sorted(path.iterdir()):
                yield from visit(child)
        elif path.suffix.casefold() in suffixes and path.is_file():
            if path.suffix.casefold() != ".pdf":
                if path.stem.casefold() in {"шаблон", "template", "agents"}:
                    return
                if path.relative_to(ROOT).as_posix() in {
                    "library/CONSTITUTION.md", "library/SOURCES.md", "library/owners/PROTOCOL.md"
                }:
                    return
            yield path

    for name in ("машина.md", "OPEN.md", *FOLDERS):
        yield from visit(ROOT / name)


def pdf_engine():
    try:
        import pymupdf
    except ImportError as exc:
        raise ValueError("Для PDF установите PyMuPDF: python3 -m pip install PyMuPDF") from exc
    return pymupdf


@contextmanager
def output(path):
    """Заменять прежний файл только после успешной записи нового."""
    path = local(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(handle.name)
    try:
        with handle:
            yield handle
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
