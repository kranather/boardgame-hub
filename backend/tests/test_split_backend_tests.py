"""The runner that splits the suite for the CI (cicd/ci/run_backend_tests.py)."""
import importlib.util
from pathlib import Path

RUNNER = Path(__file__).resolve().parents[2] / "cicd" / "ci" / "run_backend_tests.py"
TESTS = Path(__file__).resolve().parent

_spec = importlib.util.spec_from_file_location("run_backend_tests", RUNNER)
runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runner)


def _known():
    import json

    return json.loads(runner.WEIGHTS_FILE.read_text(encoding="utf-8"))


def test_every_file_runs_exactly_once():
    files = runner.test_files(TESTS)

    for groups in (2, 3, 4):
        split = runner.split(files, _known(), groups)
        flat = [p for group in split for p in group]
        assert sorted(flat) == sorted(files)


def test_the_groups_have_about_the_same_work():
    files = runner.test_files(TESTS)
    known = _known()

    loads = [sum(runner.weight(p, known) for p in group) for group in runner.split(files, known, 2)]

    assert max(loads) - min(loads) < 0.1 * sum(loads)


def test_each_group_gets_a_database_of_its_own():
    base = "postgresql://bgh:pw@postgres-test:5432/boardgame_hub_test"

    assert runner.database_url(base, 0) == base
    assert runner.database_url(base, 1) == "postgresql://bgh:pw@postgres-test:5432/boardgame_hub_2_test"
