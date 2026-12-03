from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.abstractions.user_libraries_repository import (
    UserLibrariesRepository,
)
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.repositories.abstractions.gamesession_repository import GameSessionsRepository
from app.repositories.abstractions.playgroups_repository import PlaygroupRepository
from app.repositories.abstractions.notifications_repository import (
    NotificationsRepository,
)
from app.repositories.abstractions.oauth_token_repository import OAuthTokenRepository
from app.repositories.abstractions.import_job_repository import ImportJobRepository

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_request_session
from app.services.email_services import EmailService
from app.repositories.abstractions.email_verification_repository import EmailVerificationRepository

#postgres
from app.repositories.postgresqldb.postgres_user_repository import PostgresUserRepository
from app.repositories.postgresqldb.postgres_boardgames_repository import PostgresBoardGameRepository
from app.repositories.postgresqldb.postgres_email_verification_repository import PostgresEmailVerificationRepository
from app.repositories.postgresqldb.postgres_gamesessions_repository import PostgresGameSessionsRepository
from app.repositories.postgresqldb.postgres_notifications_repository import PostgresNotificationsRepository
from app.repositories.postgresqldb.postgres_playgroups_repository import PostgresPlaygroupRepository
from app.repositories.postgresqldb.postgres_user_libraries_repository import PostgresUserLibrariesRepository
from app.repositories.postgresqldb.postgres_oauth_token_repository import PostgresOAuthTokenRepository
from app.repositories.postgresqldb.postgres_import_job_repository import PostgresImportJobRepository


# Repositories for request handlers (F4-01): FastAPI resolves
# get_request_session once per request, so every repository of a request
# shares the same session and transaction (see app.db.get_request_session).
# Outside a request (scheduler, background tasks, BGG import job) build the
# Postgres* classes directly: without a session they commit per call.


def get_user_repository(
    session: AsyncSession = Depends(get_request_session),
) -> UserRepository:
    return PostgresUserRepository(session)


def get_user_libraries_repository(
    session: AsyncSession = Depends(get_request_session),
) -> UserLibrariesRepository:
    return PostgresUserLibrariesRepository(session)


def get_boardgames_repository(
    session: AsyncSession = Depends(get_request_session),
) -> BoardgamesRepository:
    return PostgresBoardGameRepository(session)


def get_gamesessions_repository(
    session: AsyncSession = Depends(get_request_session),
) -> GameSessionsRepository:
    return PostgresGameSessionsRepository(session)


def get_playgroups_repository(
    session: AsyncSession = Depends(get_request_session),
) -> PlaygroupRepository:
    return PostgresPlaygroupRepository(session)


def get_notifications_repository(
    session: AsyncSession = Depends(get_request_session),
) -> NotificationsRepository:
    return PostgresNotificationsRepository(session)


def get_email_verification_repository(
    session: AsyncSession = Depends(get_request_session),
) -> EmailVerificationRepository:
    return PostgresEmailVerificationRepository(session)


def get_oauth_token_repository(
    session: AsyncSession = Depends(get_request_session),
) -> OAuthTokenRepository:
    return PostgresOAuthTokenRepository(session)


def get_import_job_repository(
    session: AsyncSession = Depends(get_request_session),
) -> ImportJobRepository:
    return PostgresImportJobRepository(session)


# Background tasks run after the request session is closed (F4-01): they
# must use standalone repositories, which open their own transaction per call.
def standalone_user_repository() -> UserRepository:
    return PostgresUserRepository()


def standalone_oauth_token_repository() -> OAuthTokenRepository:
    return PostgresOAuthTokenRepository()


def get_email_services() -> EmailService:
    return EmailService()
