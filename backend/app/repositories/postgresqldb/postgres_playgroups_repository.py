import uuid
from typing import List

from sqlalchemy import or_, select
from sqlalchemy.orm.attributes import flag_modified

from app.repositories.postgresqldb.base import PostgresRepository
from app.orm_models.playgroup import PlayGroupTable
from app.repositories.abstractions.playgroups_repository import PlaygroupRepository
from app.repositories.models.playgroup_repo import (
    NewPlayGroupDb,
    PlayGroupDb,
    PlayGroupInvitationDb,
    PlayGroupMemberDb,
    PlayGroupMemberRole,
    UpdatePlayGroupDb,
)


def _orm_to_pydantic(row: PlayGroupTable) -> PlayGroupDb:
    """Convert a SQLAlchemy ORM row to the Pydantic PlayGroupDb model."""
    return PlayGroupDb.model_validate(row, from_attributes=True)


async def _get_or_404(
    session, playgroup_id: uuid.UUID, for_update: bool = False
) -> PlayGroupTable:
    """Fetch a playgroup row by id, raising ValueError if not found.

    With `for_update=True` the row is locked (SELECT ... FOR UPDATE) until the
    surrounding transaction ends, so two requests changing the JSONB columns
    (members, invitations) of the same group run one after the other and no
    change is lost (F4-02). ``populate_existing`` reloads the row even if the
    request's session already holds it: the change is applied to the content
    just locked, not to the copy read earlier (see postgres_gamesessions)."""
    row = await session.get(
        PlayGroupTable,
        playgroup_id,
        with_for_update=for_update,
        populate_existing=for_update,
    )
    if not row:
        raise ValueError(f"PlayGroup {playgroup_id} not found.")
    return row


class PostgresPlaygroupRepository(PostgresRepository, PlaygroupRepository):

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def get_by_id(self, playgroup_id: uuid.UUID) -> PlayGroupDb | None:
        async with self._db() as session:
            row = await session.get(PlayGroupTable, playgroup_id)
        return _orm_to_pydantic(row) if row else None

    async def get_by_invite_code(self, invite_code: str) -> PlayGroupDb | None:
        # JSONB containment: find a group that has an invitation with this code
        # that has not been used yet
        async with self._db() as session:
            result = await session.execute(
                select(PlayGroupTable)
                .where(
                    PlayGroupTable.invitations.contains(
                        [{"code": invite_code, "used": False}]
                    )
                )
                # two groups with the same code (8 random characters: rare, but
                # nothing forbids it): the oldest one, instead of a 500 (F4-13)
                .order_by(PlayGroupTable.created_at, PlayGroupTable.id)
                .limit(1)
            )
            row = result.scalars().first()
        return _orm_to_pydantic(row) if row else None

    async def get_user_playgroups(self, user_id: uuid.UUID, limit: int) -> List[PlayGroupDb]:
        user_id_str = str(user_id)
        async with self._db() as session:
            result = await session.execute(
                select(PlayGroupTable)
                .where(
                    PlayGroupTable.members.contains([{"user_id": user_id_str}])
                )
                .limit(limit)
            )
            rows = result.scalars().all()
        return [_orm_to_pydantic(row) for row in rows]

    async def users_share_a_group(self, user_a: uuid.UUID, user_b: uuid.UUID) -> bool:
        async with self._db() as session:
            result = await session.execute(
                select(PlayGroupTable.id)
                .where(PlayGroupTable.members.contains([{"user_id": str(user_a)}]))
                .where(PlayGroupTable.members.contains([{"user_id": str(user_b)}]))
                .limit(1)
            )
            return result.first() is not None

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    async def create(self, group: NewPlayGroupDb) -> None:
        async with self._db() as session:
            row = PlayGroupTable(
                id=group.id,
                name=group.name,
                created_by=group.created_by,
                created_at=group.created_at,
                members=[m.model_dump(mode="json") for m in group.members],
                invitations=[i.model_dump(mode="json") for i in group.invitations],
            )
            session.add(row)

    async def update(self, group_id: uuid.UUID, update_data: UpdatePlayGroupDb) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, group_id)
            row.name = update_data.name

    # ------------------------------------------------------------------
    # Nested JSONB mutations
    # ------------------------------------------------------------------

    async def add_invitation(
        self, group_id: uuid.UUID, invitation: PlayGroupInvitationDb
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, group_id, for_update=True)
            row.invitations.append(invitation.model_dump(mode="json"))
            flag_modified(row, "invitations")

    async def add_playgroups_member(
        self,
        group_id: uuid.UUID,
        invite_code: str,
        member: PlayGroupMemberDb,
        added_by_user_id: uuid.UUID,
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, group_id, for_update=True)

            # Mark the invitation as used
            invitation_found = False
            for invitation in row.invitations:
                if invitation["code"] == invite_code and not invitation["used"]:
                    invitation["used"] = True
                    invitation["used_by"] = str(added_by_user_id)
                    invitation_found = True
                    break

            if not invitation_found:
                raise ValueError(f"Invite code '{invite_code}' not found or already used.")

            # Add the new member
            row.members.append(member.model_dump(mode="json"))

            flag_modified(row, "invitations")
            flag_modified(row, "members")

    async def add_member_direct(self, group_id: uuid.UUID, member: PlayGroupMemberDb) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, group_id, for_update=True)
            row.members.append(member.model_dump(mode="json"))
            flag_modified(row, "members")

    async def remove_playgroups_member(
        self, group_id: uuid.UUID, user_id: uuid.UUID
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, group_id, for_update=True)
            user_id_str = str(user_id)
            row.members = [m for m in row.members if m["user_id"] != user_id_str]
            flag_modified(row, "members")

    async def promote_admin_playgroups_member(
        self, group_id: uuid.UUID, user_id: uuid.UUID
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, group_id, for_update=True)
            user_id_str = str(user_id)

            promoted = False
            for member in row.members:
                if member["user_id"] == user_id_str:
                    member["role"] = PlayGroupMemberRole.ROLE_ADMIN.value
                    promoted = True
                    break

            if not promoted:
                raise ValueError(f"User {user_id} is not a member of group {group_id}.")

            flag_modified(row, "members")

    async def update_member_color(
        self, group_id: uuid.UUID, user_id: uuid.UUID, preferred_color: str
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, group_id, for_update=True)
            user_id_str = str(user_id)

            for member in row.members:
                if member["user_id"] == user_id_str:
                    member["preferred_color"] = preferred_color
                    break

            flag_modified(row, "members")

    async def delete(self, group_id: uuid.UUID) -> None:
        async with self._db() as session:
            row = await session.get(
                PlayGroupTable, group_id, with_for_update=True, populate_existing=True
            )
            if row is not None:
                await session.delete(row)

    async def erase_user(self, group_id: uuid.UUID, user_id: uuid.UUID) -> uuid.UUID | None:
        async with self._db() as session:
            row = await _get_or_404(session, group_id, for_update=True)
            user_id_str = str(user_id)

            row.members = [m for m in row.members if m["user_id"] != user_id_str]
            row.invitations = [
                {**i, "used_by": None} if i.get("used_by") == user_id_str else i
                for i in row.invitations
                if i.get("created_by") != user_id_str
            ]
            flag_modified(row, "members")
            flag_modified(row, "invitations")

            if not row.members:
                return None
            admins = [m for m in row.members if m["role"] == PlayGroupMemberRole.ROLE_ADMIN.value]
            if not admins:
                # the longest-standing member takes over (joined_at is ISO text)
                oldest = min(row.members, key=lambda m: m["joined_at"])
                oldest["role"] = PlayGroupMemberRole.ROLE_ADMIN.value
                admins = [oldest]
            owner = uuid.UUID(admins[0]["user_id"])
            if row.created_by == user_id:
                row.created_by = owner
            return owner

    async def scrub_user_traces(self, user_id: uuid.UUID) -> List[uuid.UUID]:
        user_id_str = str(user_id)
        async with self._db() as session:
            result = await session.execute(
                select(PlayGroupTable.id).where(
                    or_(
                        PlayGroupTable.created_by == user_id,
                        PlayGroupTable.invitations.contains([{"created_by": user_id_str}]),
                        PlayGroupTable.invitations.contains([{"used_by": user_id_str}]),
                    )
                )
            )
            group_ids = list(result.scalars().all())

        empty: List[uuid.UUID] = []
        for group_id in group_ids:
            async with self._db() as session:
                row = await _get_or_404(session, group_id, for_update=True)
                row.invitations = [
                    {**i, "used_by": None} if i.get("used_by") == user_id_str else i
                    for i in row.invitations
                    if i.get("created_by") != user_id_str
                ]
                flag_modified(row, "invitations")
                if not row.members:
                    empty.append(group_id)
                elif row.created_by == user_id:
                    admins = [
                        m for m in row.members
                        if m["role"] == PlayGroupMemberRole.ROLE_ADMIN.value
                    ]
                    row.created_by = uuid.UUID((admins or row.members)[0]["user_id"])
        return empty
