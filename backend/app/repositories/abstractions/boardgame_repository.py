from abc import ABC, abstractmethod
from typing import List, Optional

class BoardgamesRepository(ABC):

    @abstractmethod
    async def get_by_id(self, boardgame_id: str) -> Optional[dict]: #todo: replace with BoardGame
        pass
    
    @abstractmethod
    async def get_by_bgg_id(self, bgg_id: str) -> Optional[dict]: #todo: replace with BoardGame
        pass
    
    @abstractmethod
    async def get_all(self, limit: int) -> Optional[dict]: #todo: replace with BoardGame
        pass

    @abstractmethod
    async def update(self, board_game_id: str,update_data: dict ):
        pass
    
    @abstractmethod
    async def create(self, boardgame: dict) -> None:
        pass

    @abstractmethod
    async def find_all(self, query: dict, limit: int) -> List:
        pass
    #await db.boardgames.update_one({"id": existing["id"]}, merge_update)
    #@abstractmethod
    #async def create(self, boardgame: dict ) -> None:
    #    pass


#await db.boardgames.update_one({"id": existing["id"]}, merge_update)

#updated_game = await db.boardgames.find_one({"id": existing["id"]}, {"_id": 0})

#await db.boardgames.insert_one(game)

#game = await db.boardgames.find_one({"id": game_id}, {"_id": 0})

#game = await db.boardgames.find_one({"id": game_id}, {"_id": 0})
#existing = await db.boardgames.find_one({"bgg_id": bgg_id}, {"_id": 0}