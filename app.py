from __future__ import annotations

from pathlib import Path
import sys
import ctypes
import os


READ_ENCODINGS = ("utf-8-sig", "cp1251", "utf-8")


def read_text_auto(path: Path) -> str:
    last_error = None
    for encoding in READ_ENCODINGS:
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError as exc:
            last_error = exc

    if last_error:
        raise last_error
    raise RuntimeError("Не удалось прочитать файл")


def convert_value(value: str) -> str:
    value = value.strip()

    if value == "" or value == "-":
        return value

    return value.replace(".", ",")


def convert_line(line: str) -> str:
    if not line.strip():
        return line

    line_ending = ""
    content = line

    if line.endswith("\r\n"):
        line_ending = "\r\n"
        content = line[:-2]
    elif line.endswith("\n"):
        line_ending = "\n"
        content = line[:-1]

    parts = content.split(";")

    if len(parts) <= 1:
        return content + line_ending

    new_parts = [parts[0]]  # первая колонка: дата/время

    for value in parts[1:]:
        new_parts.append(convert_value(value))

    return ";".join(new_parts) + line_ending


def notify_shell(path: Path) -> None:
    """
    Просим Windows обновить отображение файла и папки.
    Это помогает, когда Desktop/OneDrive не сразу показывает новый файл.
    """
    try:
        shell32 = ctypes.windll.shell32

        SHCNE_CREATE = 0x00000002
        SHCNE_UPDATEITEM = 0x00002000
        SHCNE_UPDATEDIR = 0x00001000
        SHCNF_PATHW = 0x0005
        SHCNF_FLUSH = 0x1000

        shell32.SHChangeNotify(SHCNE_CREATE, SHCNF_PATHW | SHCNF_FLUSH, str(path), None)
        shell32.SHChangeNotify(SHCNE_UPDATEITEM, SHCNF_PATHW | SHCNF_FLUSH, str(path), None)
        shell32.SHChangeNotify(SHCNE_UPDATEDIR, SHCNF_PATHW | SHCNF_FLUSH, str(path.parent), None)
    except Exception:
        pass


def convert_file(path: Path) -> Path:
    if not path.exists():
        raise FileNotFoundError(f"Файл не найден: {path}")

    text = read_text_auto(path)
    converted_text = "".join(
        convert_line(line) for line in text.splitlines(keepends=True)
    )

    output_path = path.with_name(f"{path.stem}_excel{path.suffix}")
    temp_path = path.with_name(f"{path.stem}_excel.tmp")

    # Пишем сначала во временный файл, потом атомарно заменяем
    temp_path.write_text(converted_text, encoding="utf-8-sig")
    os.replace(temp_path, output_path)

    # Обновим дату изменения, чтобы Explorer/OneDrive быстрее заметили файл
    os.utime(output_path, None)

    # Уведомляем Explorer
    notify_shell(output_path)

    return output_path


def expand_inputs(args: list[str]) -> list[Path]:
    result: list[Path] = []

    for raw in args:
        raw = raw.strip().strip('"')
        if not raw:
            continue

        path = Path(raw)

        if path.is_dir():
            result.extend(sorted(path.glob("*.csv")))
        else:
            result.append(path)

    unique: list[Path] = []
    seen = set()

    for item in result:
        try:
            key = str(item.resolve())
        except Exception:
            key = str(item)

        if key not in seen:
            seen.add(key)
            unique.append(item)

    return unique


def main() -> int:
    files = expand_inputs(sys.argv[1:])

    if not files:
        return 1

    success = False

    for file_path in files:
        try:
            convert_file(file_path)
            success = True
        except Exception:
            pass

    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())