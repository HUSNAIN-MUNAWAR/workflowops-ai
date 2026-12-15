from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tempfile

from sqlalchemy.engine import make_url

from app.db import session


def test_relative_sqlite_url_is_anchored_to_backend_root():
    resolved = make_url(session._resolve_sqlite_url("sqlite:///./workflowops.db"))

    assert Path(resolved.database) == (
        Path(session.__file__).resolve().parents[2] / "workflowops.db"
    ).resolve()


def test_absolute_sqlite_url_and_postgres_url_are_unchanged():
    absolute_path = (Path.cwd() / "isolated.db").resolve()
    absolute = f"sqlite:///{absolute_path.as_posix()}"
    postgres = "postgresql+psycopg://user:pass@localhost/workflowops"

    assert session._resolve_sqlite_url(absolute) == absolute
    assert session._resolve_sqlite_url(postgres) == postgres


def test_concurrent_root_and_backend_startup_lock_is_deterministic():
    repo_root = Path(__file__).resolve().parents[2]
    child_code = """
import time
from app.db.session import sqlite_startup_lock

with sqlite_startup_lock():
    print('acquired', flush=True)
    time.sleep(0.25)
"""

    with tempfile.TemporaryDirectory(
        dir=repo_root, prefix=".sqlite-startup-test-"
    ) as temp_dir:
        database = (Path(temp_dir) / "startup.db").resolve()
        environment = os.environ.copy()
        environment["DATABASE_URL"] = f"sqlite:///{database.as_posix()}"
        environment["PYTHONPATH"] = str(repo_root / "backend")
        processes = [
            subprocess.Popen(
                [sys.executable, "-c", child_code],
                cwd=repo_root,
                env=environment,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            ),
            subprocess.Popen(
                [sys.executable, "-c", child_code],
                cwd=repo_root / "backend",
                env=environment,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            ),
        ]
        results = [process.communicate(timeout=15) for process in processes]

    for process, (stdout, stderr) in zip(processes, results):
        assert process.returncode == 0, stderr
        assert stdout.count("acquired") == 1
        assert not stderr
