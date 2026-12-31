import os
import sqlite3
import stat
from contextlib import closing
from pathlib import Path

from scan import human


def database(file):
    con = sqlite3.connect(file, timeout=10)
    con.executescript("""
        CREATE TABLE IF NOT EXISTS runs(
            id INTEGER PRIMARY KEY, root TEXT, stamp TEXT, total INTEGER, errors INTEGER);
        CREATE TABLE IF NOT EXISTS sizes(
            run INTEGER, path TEXT, bytes INTEGER, PRIMARY KEY(run,path)) WITHOUT ROWID;
        CREATE INDEX IF NOT EXISTS by_root ON runs(root,id);
    """)
    return con


def save(file, root, report):
    with closing(database(file)) as db, db:
        key = db.execute("""INSERT INTO runs(root,stamp,total,errors)
            VALUES (?,datetime('now','localtime'),?,?)""",
            (os.path.normcase(root), report.total, report.errors)).lastrowid
        db.executemany("INSERT INTO sizes VALUES (?,?,?)",
                       ((key, p, n) for p, n in report.directories.items()))
    return key


def history(file):
    with closing(database(file)) as db:
        return db.execute("""SELECT id,root,stamp,total,errors FROM runs ORDER BY id DESC""").fetchall()


def changes(file, current, previous):
    with closing(database(file)) as db:
        return db.execute("""
            SELECT path, max(CASE WHEN run=? THEN bytes END) old,
                   max(CASE WHEN run=? THEN bytes END) new
            FROM sizes WHERE run IN (?,?) GROUP BY path
            HAVING old IS NOT new
            ORDER BY abs(coalesce(new,0)-coalesce(old,0)) DESC LIMIT 500
        """, (previous, current, previous, current)).fetchall()


def delta(n):
    return ("+" if n > 0 else "−" if n < 0 else "") + human(abs(n))


def category(path):
    name = path.name.lower()
    if name in {".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", ".nox", ".turbo", ".parcel-cache"}:
        return name
    if name == "cache" and path.parent.name.lower() == ".next":
        return "Next.js"
    if name in {"node_modules", "__pycache__", ".venv", "venv", ".gradle", ".m2",
                "bin", "obj", "build", "dist", "npm-cache", ".npm", ".nuget"}:
        return name
    parts = "/" + path.as_posix().lower() + "/"
    for suffix, label in (
        ("pip/cache", "pip"), (".cache/pip", "pip"), (".nuget/packages", "NuGet"),
        ("appdata/local/docker", "Docker"), ("appdata/local/wsl", "WSL"),
        ("appdata/local/jetbrains", "JetBrains"), ("code/cache", "VS Code"),
        ("code/cacheddata", "VS Code"), ("code/cachedextensions", "VS Code"),
        (".gradle/caches", "Gradle"), (".m2/repository", "Maven")):
        if parts.endswith("/" + suffix + "/"):
            return label
    return None


def identity(root, path):
    """Only allow known disposable directories below an ordinary local root."""
    if category(path) not in {"node_modules", "__pycache__", "npm-cache", "pip",
                              "Gradle", "VS Code", ".pytest_cache", ".mypy_cache",
                              ".ruff_cache", ".parcel-cache", "Next.js"}:
        return None
    if not path.is_relative_to(root) or path == root or root.drive.startswith("\\\\"):
        return None
    try:
        if path.resolve(strict=True) != path:
            return None
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024:
            return None
        if not info.st_ino:
            return None
        return info.st_dev, info.st_ino, info.st_mtime_ns
    except (OSError, RuntimeError):
        return None


def candidates(root, directories):
    found = []
    for name, size in directories.items():
        path = Path(name)
        label = category(path)
        if label and size:
            found.append((size, path, label, identity(root, path)))
    return sorted(found, reverse=True)
