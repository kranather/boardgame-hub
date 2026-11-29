"""ORM models and Alembic migrations describe the same schema (F2-06).

`alembic check` compares the ORM metadata with the migrated test database and
fails if autogenerate would produce any operation. Before F2-06 it reported
`users.calendar_token` (unique index in the migration, unique constraint in
the ORM).
"""
import os
import subprocess
import sys

from tests.conftest import BACKEND_DIR


def test_alembic_check_reports_no_drift():
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "check"],
        cwd=BACKEND_DIR, env=os.environ.copy(), capture_output=True, text=True,
    )

    assert result.returncode == 0, result.stdout + result.stderr
