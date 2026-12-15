from __future__ import annotations

from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
from typing import Generator, Iterator

from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.models import Base


BACKEND_ROOT = Path(__file__).resolve().parents[2]


def _resolve_sqlite_url(url: str) -> str:
    """Anchor relative SQLite files so startup does not depend on the cwd."""
    parsed = make_url(url)
    database = parsed.database
    if (
        parsed.get_backend_name() != "sqlite"
        or not database
        or database == ":memory:"
        or database.startswith("file:")
    ):
        return url

    database_path = Path(database)
    if database_path.is_absolute():
        return url
    return str(
        parsed.set(database=(BACKEND_ROOT / database_path).resolve().as_posix())
    )


def _database_url() -> str:
    url = os.getenv("DATABASE_URL") or get_settings().database_url
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://") and "+psycopg" not in url:
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    return _resolve_sqlite_url(url)


DATABASE_URL = _database_url()
parsed_database_url = make_url(DATABASE_URL)
SQLITE_DATABASE_PATH = (
    Path(parsed_database_url.database)
    if parsed_database_url.get_backend_name() == "sqlite"
    and parsed_database_url.database
    and parsed_database_url.database != ":memory:"
    else None
)
connect_args = (
    {"check_same_thread": False, "timeout": 30.0}
    if DATABASE_URL.startswith("sqlite")
    else {}
)
engine = create_engine(
    DATABASE_URL, echo=False, future=True, pool_pre_ping=True, connect_args=connect_args
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


@contextmanager
def sqlite_startup_lock() -> Iterator[None]:
    """Serialize SQLite schema/seed startup without affecting other databases."""
    if SQLITE_DATABASE_PATH is None:
        yield
        return

    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = [
            wintypes.LPVOID,
            wintypes.BOOL,
            wintypes.LPCWSTR,
        ]
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel32.WaitForSingleObject.restype = wintypes.DWORD
        kernel32.ReleaseMutex.argtypes = [wintypes.HANDLE]
        kernel32.ReleaseMutex.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL

        mutex_name = (
            "Local\\workflowops-startup-"
            + hashlib.sha256(str(SQLITE_DATABASE_PATH).lower().encode()).hexdigest()
        )
        mutex = kernel32.CreateMutexW(None, False, mutex_name)
        if not mutex:
            raise ctypes.WinError(ctypes.get_last_error())
        wait_result = kernel32.WaitForSingleObject(mutex, 0xFFFFFFFF)
        if wait_result not in {0, 0x80}:
            kernel32.CloseHandle(mutex)
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            yield
        finally:
            kernel32.ReleaseMutex(mutex)
            kernel32.CloseHandle(mutex)
        return

    lock_path = SQLITE_DATABASE_PATH.with_name(
        SQLITE_DATABASE_PATH.name + ".startup.lock"
    )
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+b") as lock_file:
        import fcntl

        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)

        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def init_db(drop_existing: bool = False) -> None:
    if SQLITE_DATABASE_PATH is not None:
        SQLITE_DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    if drop_existing:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def has_tables() -> bool:
    return bool(inspect(engine).get_table_names())
