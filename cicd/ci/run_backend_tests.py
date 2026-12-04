"""Runs the backend tests in several processes at once (F9-08).

The suite is about 480 tests that spend their time in the database. On the CI
it took 8 minutes in one process. The test files are split into groups of
about the same duration, and each group runs in its own pytest process against
its own database on the same PostgreSQL service: no dependency, the same
tests, the same conftest.

    python ../cicd/ci/run_backend_tests.py        # from backend/, TEST_DATABASE_URL set

BACKEND_TEST_PROCESSES: how many processes (default 2; 1 = a single pytest).
cicd/ci/backend-test-weights.json has the seconds each file took once: it only
balances the groups, a file that is not in it counts by its number of tests.
Database names end in "_test", like the one of TEST_DATABASE_URL: the
conftest refuses anything else.
"""
import asyncio
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import asyncpg

SECONDS_PER_UNKNOWN_TEST = 0.4
WEIGHTS_FILE = Path(__file__).with_name("backend-test-weights.json")


def test_files(tests_dir: Path) -> list[Path]:
    return sorted(tests_dir.glob("test_*.py"))


def weight(path: Path, known: dict[str, float]) -> float:
    if path.name in known:
        return known[path.name]
    count = len(re.findall(r"^(?:async )?def test_", path.read_text(encoding="utf-8"), re.M))
    return max(count, 1) * SECONDS_PER_UNKNOWN_TEST


def split(files: list[Path], known: dict[str, float], groups: int) -> list[list[Path]]:
    """Longest first, each file to the group with the least work so far."""
    result: list[list[Path]] = [[] for _ in range(groups)]
    load = [0.0] * groups
    for path in sorted(files, key=lambda p: (-weight(p, known), p.name)):
        i = load.index(min(load))
        result[i].append(path)
        load[i] += weight(path, known)
    return [sorted(group) for group in result if group]


def database_url(base: str, index: int) -> str:
    """The first group uses the database of TEST_DATABASE_URL, the others one
    of their own: boardgame_hub_test -> boardgame_hub_2_test."""
    if index == 0:
        return base
    head, sep, query = base.partition("?")
    prefix, _, name = head.rpartition("/")
    if not name.endswith("_test"):
        raise SystemExit(f"TEST_DATABASE_URL must end in _test (got {name!r})")
    return f"{prefix}/{name[: -len('_test')]}_{index + 1}_test{sep}{query}"


async def create_database(base: str, url: str) -> None:
    name = url.partition("?")[0].rpartition("/")[2]
    conn = await asyncpg.connect(base)
    try:
        await conn.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        await conn.execute(f'CREATE DATABASE "{name}"')
    finally:
        await conn.close()


def main() -> int:
    base = os.environ.get("TEST_DATABASE_URL")
    if not base:
        print("ERRORE: TEST_DATABASE_URL non impostata", file=sys.stderr)
        return 2
    processes = max(1, int(os.environ.get("BACKEND_TEST_PROCESSES", "2")))
    backend = Path.cwd()
    files = test_files(backend / "tests")
    known = json.loads(WEIGHTS_FILE.read_text(encoding="utf-8")) if WEIGHTS_FILE.exists() else {}
    groups = split(files, known, processes) if processes > 1 else [files]

    runs = []
    for index, group in enumerate(groups):
        url = database_url(base, index)
        if index > 0:
            asyncio.run(create_database(base, url))
        log = backend / f".pytest-group-{index + 1}.log"
        command = [sys.executable, "-m", "pytest", "-q", "--durations=8", "-p", "no:cacheprovider",
                   *[str(p.relative_to(backend)) for p in group]]
        handle = log.open("w", encoding="utf-8")
        process = subprocess.Popen(command, cwd=backend, stdout=handle, stderr=subprocess.STDOUT,
                                   env={**os.environ, "TEST_DATABASE_URL": url})
        runs.append((index, group, process, handle, log))

    started = time.monotonic()
    code = 0
    for index, group, process, handle, log in runs:
        process.wait()
        handle.close()
        expected = sum(weight(p, known) for p in group)
        print(f"===== group {index + 1}/{len(runs)}: {len(group)} files, ~{expected:.0f} s expected, "
              f"exit {process.returncode}, {time.monotonic() - started:.0f} s since the start =====")
        print(log.read_text(encoding="utf-8"))
        log.unlink()
        code = code or process.returncode
    return code


if __name__ == "__main__":
    sys.exit(main())
