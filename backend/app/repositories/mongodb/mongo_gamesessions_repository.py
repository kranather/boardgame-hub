from typing import List, Literal, Optional

from app.db import db
from app.repositories.abstractions.gamesession_repository import GameSessionsRepository
from app.helpers.helper_service import now_iso


class MongoGameSessionsRepository(GameSessionsRepository):
    async def get_by_id(
        self, gamesession_id: str
    ) -> Optional[dict]:  # todo: replace with BoardGame
        return await db.gamesessions.find_one({"id": gamesession_id}, {"_id": 0})

    async def get_all(
        self, limit: int = 1000
    ) -> Optional[List]:  # todo: replace with BoardGame
        return await db.gamesessions.find().sort("created_at", -1).to_list(limit)

    # todo: find a way to possibly pass the order
    async def find_all(self, query: dict, limit: int = 500) -> List:
        return await db.gamesessions.find(query, {"_id": 0}).to_list(limit)

    async def update(self, gamesession_id: str, update_data: dict) -> None:
        await db.gamesessions.update_one({"id": gamesession_id}, update_data)

    async def create(self, gamesession: dict) -> None:
        await db.gamesessions.insert_one(gamesession)

    async def update_session_status_response(
        session_id: str, user_id: str, response: Literal["accepted", "declined"]
    ) -> None:
        await db.gamesessions.update_one(
            {"id": session_id, "participants.user_id": user_id},
            {
                "$set": {
                    "participants.$.status": response,
                    "participants.$.responded_at": now_iso(),
                }
            },
        )

    async def close_session(
        self, gamesession_id: str, final_date: str, final_game: str
    ) -> None:
        await db.gamesessions.update_one(
            {"id": gamesession_id},
            {
                "$set": {
                    "status": "closed",
                    "final_date": final_date,
                    "final_board_game_id": final_game,
                }
            },
        )

    async def remove_session_vote(self, gamesession_id: str, user_id: str) -> None:
        await db.gamesessions.update_one(
            {"id": gamesession_id}, {"$pull": {"date_poll.votes": {"user_id": user_id}}}
        )

    async def add_session_vote(
        self, gamesession_id: str, user_id: str, option_id: str
    ) -> None:
        await db.gamesessions.update_one(
            {"id": gamesession_id},
            {
                "$push": {
                    "date_poll.votes": {
                        "user_id": user_id,
                        "option_id": option_id,
                        "voted_at": now_iso(),
                    }
                }
            },
        )

    async def cancel_session(self, gamesession_id: str) -> None:
        await db.gamesessions.update_one(
            {"id": gamesession_id}, {"$set": {"status": "cancelled"}}
        )
        # todo: maybe update also the datemodify?
