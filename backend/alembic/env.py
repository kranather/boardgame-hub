from dotenv import load_dotenv
load_dotenv()  # carica il .env prima che gli import dell'app leggano os.environ

import asyncio
import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

# ---------------------------------------------------------------------------
# Import ALL ORM models here so Alembic can detect them during autogenerate.
# If you add a new table, import its model in this file.
# ---------------------------------------------------------------------------
from app.orm_models.base import Base
from app.orm_models.boardgame import BoardGameTable  # noqa: F401
from app.orm_models.user import UserTable            # noqa: F401
from app.orm_models.email_verification_token import EmailVerificationTokenTable  # noqa: F401
from app.orm_models.game_session import GameSessionTable, SessionParticipantTable, SessionPollTable, PollOptionTable, PollVoteTable  # noqa: F401
from app.orm_models.notification import NotificationTable                        # noqa: F401
from app.orm_models.playgroup import PlayGroupTable, PlayGroupMemberTable, PlayGroupInvitationTable  # noqa: F401
from app.orm_models.user_library import UserLibraryTable                        # noqa: F401
from app.orm_models.oauth_token import OAuthTokenTable                           # noqa: F401
from app.orm_models.import_job import ImportJobTable                             # noqa: F401
 
# Alembic Config object — gives access to alembic.ini values
config = context.config

# Setup Python logging from alembic.ini
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# The metadata Alembic will compare against the DB for autogenerate
target_metadata = Base.metadata


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_url() -> str:
    """Read the DB URL from the environment at runtime, not from alembic.ini."""
    return os.environ["DATABASE_URL_MIGRATIONS"]


def run_migrations_offline() -> None:
    """Run migrations without an actual DB connection (generates SQL scripts)."""
    context.configure(
        url=get_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    url = get_url()
    connectable = create_async_engine(url)

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())