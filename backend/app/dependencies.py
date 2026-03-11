from app.repositories.mongodb.mongo_user_repository import MongoUserRepository
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.abstractions.user_libraries_repository import (
    UserLibrariesRepository,
)
from app.repositories.mongodb.mongo_user_libraries_repository import (
    MongoUserLibrariesRepository,
)
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.repositories.mongodb.mongo_boardgames_repository import (
    MongoBoardGameRepository,
)
from app.repositories.abstractions.gamesession_repository import GameSessionsRepository
from app.repositories.mongodb.mongo_gamesessions_repository import (
    MongoGameSessionsRepository,
)
from app.repositories.mongodb.mongo_playgroups_repository import (
    MongoPlaygroupRepository,
)
from app.repositories.abstractions.playgroups_repository import PlaygroupRepository
from app.repositories.abstractions.notifications_repository import (
    NotificationsRepository,
)
from app.repositories.mongodb.mongo_notifications_repository import (
    MongoNotificationsRepository,
)


def get_user_repository() -> UserRepository:
    return MongoUserRepository()


def get_user_libraries_repository() -> UserLibrariesRepository:
    return MongoUserLibrariesRepository()


def get_boardgames_repository() -> BoardgamesRepository:
    return MongoBoardGameRepository()


def get_gamesessions_repository() -> GameSessionsRepository:
    return MongoGameSessionsRepository()


def get_playgroups_repository() -> PlaygroupRepository:
    return MongoPlaygroupRepository()


def get_notifications_repository() -> NotificationsRepository:
    return MongoNotificationsRepository()
