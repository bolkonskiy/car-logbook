"""Создать самостоятельную папку бортжурнала из чистого шаблона."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
LIST = ROOT / "tools/template.sha256"


def originals():
    """Переносим только перечисленные файлы из неизменённого комплекта."""
    files = {}
    if LIST.is_symlink() or LIST.resolve() != LIST:
        raise ValueError("Нужен оригинал списка файлов")
    for line in LIST.read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        rel = Path(name)
        src = ROOT / rel
        if (rel.is_absolute() or ".." in rel.parts or src.resolve() != src
                or not src.is_relative_to(ROOT) or ".git" in rel.parts or "private" in rel.parts):
            raise ValueError(f"Недопустимый путь {name}")
        # Поддержка клонов Windows с автоматической заменой LF на CRLF.
        data = src.read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Изменён файл {name}. Возьмите свежую копию шаблона.")
        files[rel] = data
    if not {Path("AGENTS.md"), Path("машина.md"), Path(".gitignore")} <= files.keys():
        raise ValueError("Неполный комплект файлов")
    files[LIST.relative_to(ROOT)] = LIST.read_bytes()
    return files


def create(target, git=False):
    target = target.expanduser()
    if target.is_symlink() or target.exists():
        raise ValueError("Папка уже существует. Выберите новое имя, чтобы сохранить прежние записи")
    target = target.resolve()
    if target.is_relative_to(ROOT) or any((p / ".git").exists() for p in target.parents):
        raise ValueError("Выберите отдельную папку за пределами исходника и других репозиториев")
    if git and not shutil.which("git"):
        raise ValueError("Git не найден. Можно начать без параметра --git")
    files = originals()
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name, data in files.items():
        dest = target / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as f:
            f.write(data)
    for folder in ("books", "photos", "logs"):
        (target / "private" / folder).mkdir(parents=True, exist_ok=True)
    if git:
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        subprocess.run(["git", "init", "-b", "main"], cwd=target, env=env, check=True)
    print(f"Бортжурнал создан в {target}")
    print("Откройте эту папку в агенте и заполните машина.md. Сеть и отправка данных не нужны.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Путь к новой папке машины")
    parser.add_argument("--git", action="store_true", help="Начать локальную историю без подключения сервера")
    args = parser.parse_args()
    try:
        create(args.folder, args.git)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
