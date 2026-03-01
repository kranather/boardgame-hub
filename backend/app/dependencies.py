from app.repositories.mongo_user_repository import MongoUserRepository
from app.repositories.abstractions.user_repository import UserRepository
from app.repositories.abstractions.user_libraries_repository import UserLibrariesRepository
from app.repositories.mongo_user_libraries_repository import MongoUserLibrariesRepository

def get_user_repository() -> UserRepository:
    return MongoUserRepository()

def get_user_libraries_repository() -> UserLibrariesRepository:
    return MongoUserLibrariesRepository()