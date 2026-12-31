"""On-demand checks for duplicate or stale files."""
import hashlib
import os
import stat
from collections import defaultdict
from pathlib import Path
from time import time

from scan import Cancelled, scan


def signature(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def inspect(root, path):
    if not path.is_relative_to(root) or path.resolve(strict=True) != path:
        raise ValueError("Путь изменился")
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError("Ссылка или специальный файл")
    return signature(info)


def digest(path, token, stop):
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        if signature(os.fstat(stream.fileno())) != token:
            raise ValueError("Файл изменился")
        while chunk := stream.read(1024 * 1024):
            if stop():
                raise Cancelled
            sha.update(chunk)
        if signature(os.fstat(stream.fileno())) != token:
            raise ValueError("Файл изменился")
    return sha.digest()


def find(root, minimum, stop, progress):
    sizes = defaultdict(list)

    def visit(name, info):
        if info.st_size >= max(1, minimum):
            sizes[info.st_size].append(name)

    report = scan(root, visit=visit, cancelled=stop, update=progress)
    errors = report.errors
    rows = []
    group = 0
    for size in sorted(sizes, reverse=True):
        if stop():
            raise Cancelled
        if len(sizes[size]) < 2:
            continue
        matches = defaultdict(list)
        for name in sorted(sizes[size]):
            if stop():
                raise Cancelled
            path = Path(name)
            try:
                token = inspect(root, path)
                key = digest(path, token, stop)
                matches[key].append((path, token))
            except (OSError, ValueError, RuntimeError):
                if stop():
                    raise Cancelled
                errors += 1
        for key, copies in matches.items():
            if len(copies) > 1:
                group += 1
                for path, token in copies:
                    rows.append((path, token, group, key))
    return rows, errors


def verify(root, rows, selected, stop):
    keep = {group: (path, token) for path, token, group, key in rows if path not in selected}
    checked = {}
    for path, token, group, key in rows:
        if path not in selected:
            continue
        if group not in keep:
            raise ValueError("Оставьте хотя бы один файл в каждой группе.")
        survivor, saved = keep[group]
        if group not in checked:
            if inspect(root, survivor) != saved or digest(survivor, saved, stop) != key:
                raise ValueError("Оставляемый файл изменился")
            checked[group] = True
        if inspect(root, path) != token or digest(path, token, stop) != key:
            raise ValueError("Копия изменилась")
    return keep


def stale(root, days, stop, progress):
    cutoff = time() - days * 86400
    rows = []
    skipped = 0

    def visit(name, info):
        nonlocal skipped
        if info.st_mtime >= cutoff or not info.st_size:
            return
        if not name.lower().endswith((".tmp", ".temp", ".crdownload", ".part")):
            return
        path = Path(name)
        try:
            token = inspect(root, path)
            if token[3] / 1e9 < cutoff:
                rows.append((path, token, path.suffix.lower(), None))
        except (OSError, ValueError, RuntimeError):
            skipped += 1

    report = scan(root, visit=visit, cancelled=stop, update=progress)
    rows.sort(key=lambda row: -row[1][2])
    return rows, report.errors + skipped
