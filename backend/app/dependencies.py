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

from app.services.email_services import EmailService
from app.repositories.abstractions.email_verification_repository import EmailVerificationRepository

#MongoDb
# from app.repositories.mongodb.mongo_user_repository import MongoUserRepository
# from app.repositories.mongodb.mongo_user_libraries_repository import (
#     MongoUserLibrariesRepository,
# )
# from app.repositories.mongodb.mongo_boardgames_repository import (
#     MongoBoardGameRepository,
# )
# from app.repositories.mongodb.mongo_gamesessions_repository import (
#     MongoGameSessionsRepository,
# )
# from app.repositories.mongodb.mongo_playgroups_repository import (
#     MongoPlaygroupRepository,
# )
# from app.repositories.mongodb.mongo_notifications_repository import (
#     MongoNotificationsRepository,
# )
# from app.repositories.mongodb.mongo_email_verification_repository import MongoEmailVerificationRepository

#postgres
from app.repositories.postgresqldb.postgres_user_repository import PostgresUserRepository
from app.repositories.postgresqldb.postgres_boardgames_repository import PostgresBoardGameRepository
from app.repositories.postgresqldb.postgres_email_verification_repository import PostgresEmailVerificationRepository
from app.repositories.postgresqldb.postgres_gamesessions_repository import PostgresGameSessionsRepository
from app.repositories.postgresqldb.postgres_notifications_repository import PostgresNotificationsRepository
from app.repositories.postgresqldb.postgres_playgroups_repository import PostgresPlaygroupRepository
from app.repositories.postgresqldb.postgres_user_libraries_repository import PostgresUserLibrariesRepository


def get_user_repository() -> UserRepository:
    #return MongoUserRepository()
    return PostgresUserRepository()


def get_user_libraries_repository() -> UserLibrariesRepository:
    #return MongoUserLibrariesRepository()
    return PostgresUserLibrariesRepository()


def get_boardgames_repository() -> BoardgamesRepository:
    #return MongoBoardGameRepository()
    return PostgresBoardGameRepository()


def get_gamesessions_repository() -> GameSessionsRepository:
    #return MongoGameSessionsRepository()
    return PostgresGameSessionsRepository()


def get_playgroups_repository() -> PlaygroupRepository:
    #return MongoPlaygroupRepository()
    return PostgresPlaygroupRepository()


def get_notifications_repository() -> NotificationsRepository:
    #return MongoNotificationsRepository()
    return PostgresNotificationsRepository()

def get_email_verification_repository() -> EmailVerificationRepository:
    #return MongoEmailVerificationRepository()
    return PostgresEmailVerificationRepository()

def get_email_services() -> EmailService:
    return EmailService()