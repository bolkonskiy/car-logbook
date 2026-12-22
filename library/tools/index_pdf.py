"""Заново собрать локальный постраничный индекс PDF."""
import argparse
import json

from _common import INDEX, ROOT, documents, output, pdf_engine


def build():
    pdf = pdf_engine()
    pages = empty = 0
    with output(INDEX) as target:
        for path in documents({".pdf"}):
            rel = path.relative_to(ROOT).as_posix()
            stat = path.stat()
            print(rel)
            with pdf.open(str(path)) as book:
                if not book.is_pdf or book.needs_pass:
                    raise ValueError(f"Нужен PDF без пароля: {rel}")
                for number, page in enumerate(book, 1):
                    text = " ".join(page.get_text().split())
                    pages += 1
                    if not text:
                        empty += 1
                        continue
                    row = [rel, stat.st_size, stat.st_mtime_ns, number, text]
                    target.write((json.dumps(row, ensure_ascii=False) + "\n").encode())
    print(f"{INDEX.relative_to(ROOT)} · страниц {pages}, без текста {empty}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        build()
    except Exception as error:
        parser.error(str(error))
