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


def get_user_repository() -> UserRepository:
    return PostgresUserRepository()


def get_user_libraries_repository() -> UserLibrariesRepository:
    return PostgresUserLibrariesRepository()


def get_boardgames_repository() -> BoardgamesRepository:
    return PostgresBoardGameRepository()


def get_gamesessions_repository() -> GameSessionsRepository:
    return PostgresGameSessionsRepository()


def get_playgroups_repository() -> PlaygroupRepository:
    return PostgresPlaygroupRepository()


def get_notifications_repository() -> NotificationsRepository:
    return PostgresNotificationsRepository()

def get_email_verification_repository() -> EmailVerificationRepository:
    return PostgresEmailVerificationRepository()

def get_email_services() -> EmailService:
    return EmailService()

def get_oauth_token_repository() -> OAuthTokenRepository:
    return PostgresOAuthTokenRepository()