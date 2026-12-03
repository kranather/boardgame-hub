"""boardgames.normalized_name (F4-05): written on create, indexed, used by the
name deduplication; and the migration that fills it for the existing games."""
import importlib.util
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import text

from app.db import engine
from app.helpers.helper_game_service import normalize_game_name
from tests.conftest import BACKEND_DIR
from tests.test_game_dedup import _create_manual, _import_bgg

PREVIOUS_REVISION = "5a6b7c8d9e0f"
MIGRATION = os.path.join(BACKEND_DIR, "alembic", "versions", "20261203_add_boardgames_normalized_name.py")
NAMES = [
    "Carcassonne", "Carcassonne 2nd Edition", "Château Roquefort", "Agricola (Revised Edition)",
    "Ticket to Ride: Europe", "  Twilight   Imperium  ", "7 Wonders Duel", "Édition spéciale",
]


async def _stored(game_id) -> str:
    async with engine.connect() as conn:
        return (await conn.execute(
            text("SELECT normalized_name FROM boardgames WHERE id = :id"), {"id": str(game_id)}
        )).scalar_one()


async def test_a_manual_game_and_an_imported_one_store_their_normalized_name(client, make_user):
    user = await make_user()
    manual = await _create_manual(client, user, "Château Roquefort")
    imported = await _import_bgg("822", "Carcassonne 2nd Edition", 2015)

    assert await _stored(manual["id"]) == normalize_game_name("Château Roquefort") == "chateau roquefort"
    assert await _stored(imported) == "carcassonne"


async def test_the_lookup_goes_through_the_index(client):
    async with engine.connect() as conn:
        await conn.execute(text("SET enable_seqscan = off"))
        plan = "\n".join((await conn.execute(text(
            "EXPLAIN SELECT id FROM boardgames WHERE normalized_name = 'carcassonne'"
        ))).scalars())
    assert "ix_boardgames_normalized_name" in plan, plan


async def test_the_dedup_still_links_an_edition_to_the_manual_game(client, make_user):
    user = await make_user()
    manual = await _create_manual(client, user, "Carcassonne")

    game_id = await _import_bgg("822", "Carcassonne 2nd Edition")

    assert str(game_id) == manual["id"]


def test_the_migration_normalizes_exactly_like_the_application():
    """The migration has a frozen copy of normalize_game_name: if the function
    changes, this fails, and the column needs a migration that recomputes it."""
    spec = importlib.util.spec_from_file_location("normalized_name_migration", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    for name in NAMES:
        assert module._normalize_game_name(name) == normalize_game_name(name), name


# --- the migration --------------------------------------------------------------------------

def _alembic(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR, env=os.environ.copy(), capture_output=True, text=True,
    )


@pytest.fixture
async def one_revision_back():
    await engine.dispose()
    result = _alembic("downgrade", PREVIOUS_REVISION)
    assert result.returncode == 0, result.stderr
    try:
        yield
    finally:
        await engine.dispose()
        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM boardgames"))
        result = _alembic("upgrade", "head")
        await engine.dispose()
        assert result.returncode == 0, result.stderr


async def test_upgrade_fills_the_column_of_the_existing_games(one_revision_back):
    ids = {}
    async with engine.begin() as conn:
        for name in NAMES:
            ids[name] = str(uuid.uuid4())
            await conn.execute(text(
                "INSERT INTO boardgames (id, canonical_name, genres, categories, metadata_sources, created_at) "
                "VALUES (:id, :name, '{}', '{}', '[]'::jsonb, :now)"
            ), {"id": ids[name], "name": name, "now": datetime.now(timezone.utc)})

    result = _alembic("upgrade", "head")
    await engine.dispose()

    assert result.returncode == 0, result.stderr
    for name, game_id in ids.items():
        assert await _stored(game_id) == normalize_game_name(name), name
    async with engine.connect() as conn:
        nullable = (await conn.execute(text(
            "SELECT is_nullable FROM information_schema.columns "
            "WHERE table_name = 'boardgames' AND column_name = 'normalized_name'"
        ))).scalar_one()
    assert nullable == "NO"


async def test_upgrade_works_on_an_empty_catalogue(one_revision_back):
    result = _alembic("upgrade", "head")
    await engine.dispose()
    assert result.returncode == 0, result.stderr
