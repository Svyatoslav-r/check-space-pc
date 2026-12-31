"""Find large directories and files in one pass."""
import argparse
import heapq
import os
import stat
import sys
from dataclasses import dataclass, field
from time import monotonic


@dataclass
class Report:
    files: list = field(default_factory=list)
    folders: list = field(default_factory=list)
    total: int = 0
    count: int = 0
    errors: int = 0
    links: int = 0
    tree: dict = field(default_factory=dict)
    directories: dict = field(default_factory=dict)
    types: dict = field(default_factory=dict)


class Cancelled(Exception):
    pass


def scan(root, limit=20, minimum=0, progress=False, *, update=None, cancelled=None, collect=False, visit=None):
    report = Report()
    start = monotonic()

    def add(parent, name, size, folder):
        if collect and size:
            children = report.tree.setdefault(parent, [])
            item = (size, name, folder)
            if len(children) < 80:
                heapq.heappush(children, item)
            else:
                heapq.heappushpop(children, item)

    def record(heap, size, path):
        if size >= minimum:
            if len(heap) < limit:
                heapq.heappush(heap, (size, path))
            else:
                heapq.heappushpop(heap, (size, path))

    def warn(error):
        report.errors += 1
        if sys.stderr and report.errors <= 5:
            print(error, file=sys.stderr)

    # A closing marker measures all bytes added since entering the folder.
    root = os.fspath(root)
    stack = [(root, None)]
    def checkpoint():
        nonlocal start
        if cancelled and cancelled():
            raise Cancelled
        if update and monotonic() - start > 0.2:
            update(report.count, report.total)
            start = monotonic()

    while stack:
        checkpoint()
        path, before = stack.pop()
        if before is not None:
            record(report.folders, report.total - before, path)
            if collect:
                report.directories[path] = report.total - before
            add(os.path.dirname(path), os.path.basename(path), report.total - before, True)
            continue
        if progress and monotonic() - start >= 1:
            print(f"\rФайлов проверено — {report.count}", end="", flush=True, file=sys.stderr)
            start = monotonic()
        is_root = path == root
        try:
            with os.scandir(path) as entries:
                if not is_root:
                    stack.append((path, report.total))
                for entry in entries:
                    checkpoint()
                    try:
                        info = entry.stat(follow_symlinks=False)
                        if (stat.S_ISLNK(info.st_mode) or
                                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                            report.links += 1
                        elif stat.S_ISDIR(info.st_mode):
                            stack.append((entry.path, None))
                        elif stat.S_ISREG(info.st_mode):
                            report.count += 1
                            if visit:
                                visit(entry.path, info)
                            if collect:
                                ext = os.path.splitext(entry.name)[1].lower() or "Без расширения"
                                report.types[ext] = report.types.get(ext, 0) + info.st_size
                            report.total += info.st_size
                            record(report.files, info.st_size, entry.path)
                            add(path, entry.name, info.st_size, False)
                    except OSError as error:
                        warn(error)
        except OSError as error:
            if is_root:
                raise
            warn(error)
    report.files.sort(reverse=True)
    report.folders.sort(reverse=True)
    return report


def human(size):
    for unit in ("B", "KiB", "MiB", "GiB", "TiB", "PiB"):
        if size < 1024 or unit == "PiB":
            return f"{size:.2f} {unit}"
        size /= 1024


def main():
    parser = argparse.ArgumentParser(description="Поиск крупных папок и файлов")
    parser.add_argument("path", nargs="?", help="Диск или папка. Без пути откроется окно выбора.")
    parser.add_argument("--top", type=int, default=20, help="Строк в каждом списке")
    parser.add_argument("--min-mib", type=int, default=0, help="Минимальный размер в МиБ")
    args = parser.parse_args()
    if args.top < 1 or args.min_mib < 0:
        parser.error("Нужно --top >= 1 и --min-mib >= 0")
    path = args.path
    if not path:
        from tkinter.filedialog import askdirectory
        path = askdirectory(title="Выберите диск или папку", mustexist=True)
        if not path:
            return
    if os.name == "nt" and len(path) == 2 and path.endswith(":"):
        path += os.sep
    start = monotonic()
    try:
        result = scan(os.path.abspath(path), args.top, args.min_mib * 1024**2, True)
    except OSError as error:
        parser.error(str(error))
    print(f"\nФайлов — {result.count}, суммарно {human(result.total)}, "
          f"время {monotonic()-start:.1f} с")
    print(f"Пропущено ссылок и точек повторной обработки — {result.links}, ошибок — {result.errors}")
    for title, rows in [("Папки с подпапками", result.folders), ("Файлы", result.files)]:
        print(f"\n{title}")
        if not rows:
            print("Нет совпадений")
        for size, name in rows:
            print(f"{human(size):>14}  {name}")


if __name__ == "__main__":
    if os.name == "nt":
        for stream in (sys.stdout, sys.stderr):
            if not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        main()
    finally:
        if getattr(sys, "frozen", False) and len(sys.argv) == 1 and sys.stdin.isatty():
            input("\nНажмите Enter, чтобы закрыть окно...")
