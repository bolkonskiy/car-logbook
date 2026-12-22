"""Сохранить страницу PDF или её часть в private/excerpts/."""
import argparse
import hashlib
from pathlib import Path

from _common import ROOT, local, output, pdf_engine


def render(path, number, crop):
    path = local(path)
    if path.suffix.casefold() != ".pdf" or not path.is_file():
        raise ValueError(f"Файл PDF не найден: {path}")
    pdf = pdf_engine()
    with pdf.open(str(path)) as book:
        if not book.is_pdf or book.needs_pass:
            raise ValueError("Нужен PDF без пароля")
        if not 1 <= number <= len(book):
            raise ValueError(f"Номер страницы должен быть от 1 до {len(book)}")
        page = book[number - 1]
        rect = page.rect
        if crop:
            x0, y0, x1, y1 = crop
            if not (0 <= x0 < x1 <= rect.width and 0 <= y0 < y1 <= rect.height):
                raise ValueError(f"Область вне страницы {rect.width:g} × {rect.height:g}")
            rect = pdf.Rect(*crop)
        if rect.width * rect.height * 4 > 25_000_000:
            raise ValueError("Слишком большая страница, выберите фрагмент через --crop")
        pixmap = page.get_pixmap(dpi=144, clip=rect)
        key = f"{path.relative_to(ROOT).as_posix()}|{crop}"
        tag = hashlib.sha256(key.encode()).hexdigest()[:10]
        target = Path("private/excerpts") / f"{path.stem[:48]}-p{number}-{tag}.png"
        with output(target) as handle:
            handle.write(pixmap.tobytes("png"))
        print(target.as_posix())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="Путь к PDF от корня бортжурнала")
    parser.add_argument("page", type=int, help="Номер страницы PDF, начиная с 1")
    parser.add_argument("--crop", type=float, nargs=4, metavar=("X0", "Y0", "X1", "Y1"),
                        help="Координаты углов в пунктах от верхнего левого угла")
    args = parser.parse_args()
    try:
        render(args.pdf, args.page, args.crop)
    except Exception as error:
        parser.error(str(error))
