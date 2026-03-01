from app.repositories.mongo_user_repository import MongoUserRepository
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.abstractions.user_libraries_repository import UserLibrariesRepository
from app.repositories.mongo_user_libraries_repository import MongoUserLibrariesRepository
from app.repositories.abstractions.boardgame_repository import BoardgamesRepository
from app.repositories.mongo_boardgames_repository import MongoBoardGameRepository

def get_user_repository() -> UserRepository:
    return MongoUserRepository()

def get_user_libraries_repository() -> UserLibrariesRepository:
    return MongoUserLibrariesRepository()

def get_boardgames_repository() -> BoardgamesRepository:
    return MongoBoardGameRepository()