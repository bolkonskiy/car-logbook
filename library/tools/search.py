"""Найти все слова запроса в одной строке заметки или на одной странице PDF."""
import argparse
import json
import sys
import unicodedata
from itertools import islice

from _common import INDEX, ROOT, documents, local


def normalize(text):
    return unicodedata.normalize("NFC", text).casefold().replace("ё", "е")


def rows():
    for path in documents({".md", ".txt"}):
        name = path.relative_to(ROOT).as_posix()
        with path.open(encoding="utf-8-sig", errors="replace") as source:
            for number, line in enumerate(source, 1):
                if path.name == "INDEX.md" and ("ШАБЛОН.md" in line or "library/tools/search.py" in line):
                    continue
                yield f"{name}:{number}", line

    if not local(INDEX).is_file():
        return
    books = {p.relative_to(ROOT).as_posix(): p.stat() for p in documents({".pdf"})}
    stale = False
    with INDEX.open(encoding="utf-8") as source:
        for line in source:
            name, size, modified, number, text = json.loads(line)
            stat = books.get(name)
            if not stat or (size, modified) != (stat.st_size, stat.st_mtime_ns):
                if not stale:
                    print("Книги изменились. Обновите индекс через index_pdf.py.", file=sys.stderr)
                    stale = True
                continue
            yield f"{name} · PDF с. {number}", text


def matches(words):
    for location, text in rows():
        line = " ".join(text.split())
        folded = normalize(line)
        if all(word in folded for word in words):
            start = max(0, folded.index(words[0]) - 70)
            end = start + 210
            fragment = ("…" if start else "") + line[start:end] + ("…" if end < len(line) else "")
            yield f"{location}\n  {fragment}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", help="Слова для поиска")
    parser.add_argument("--limit", type=int, default=20, help="Максимум результатов, по умолчанию 20")
    args = parser.parse_args()
    words = normalize(args.query).split()
    if not words or args.limit < 1:
        parser.error("Нужен непустой запрос и положительный лимит")
    try:
        hits = 0
        for hits, match in enumerate(islice(matches(words), args.limit), 1):
            print(match)
        if not hits:
            print("Совпадений нет.")
    except (OSError, ValueError, TypeError, RuntimeError) as error:
        parser.error(str(error))
