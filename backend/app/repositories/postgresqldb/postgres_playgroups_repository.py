import uuid
from typing import List

from sqlalchemy import exists, or_, select

from app.repositories.postgresqldb.base import PostgresRepository
from app.orm_models.playgroup import (
    PlayGroupInvitationTable,
    PlayGroupMemberTable,
    PlayGroupTable,
)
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


def _member_row(member: PlayGroupMemberDb) -> PlayGroupMemberTable:
    return PlayGroupMemberTable(
        user_id=member.user_id,
        role=member.role.value,
        joined_at=member.joined_at,
        preferred_color=member.preferred_color,
    )


def _invitation_row(invitation: PlayGroupInvitationDb) -> PlayGroupInvitationTable:
    return PlayGroupInvitationTable(
        id=invitation.id,
        code=invitation.code,
        created_by=invitation.created_by,
        created_at=invitation.created_at,
        used=invitation.used,
        used_by=invitation.used_by,
    )


async def _get_or_404(
    session, playgroup_id: uuid.UUID, for_update: bool = False
) -> PlayGroupTable:
    """Fetch a playgroup row by id, raising ValueError if not found.

    With `for_update=True` the group row is locked (SELECT ... FOR UPDATE)
    until the surrounding transaction ends, so two requests changing the
    members or the invitations of the same group run one after the other: the
    rules that look at the whole group (the last admin, a code used once) hold
    even when they arrive together (F4-02). ``populate_existing`` reloads the
    row and its members and invitations even if the request's session already
    holds them: the change is applied to the content just locked, not to the
    copy read earlier (see postgres_gamesessions)."""
    row = await session.get(
        PlayGroupTable,
        playgroup_id,
        with_for_update=for_update,
        populate_existing=for_update,
    )
    if not row:
        raise ValueError(f"PlayGroup {playgroup_id} not found.")
    return row


def _drop_invitations_of(row: PlayGroupTable, user_id: uuid.UUID) -> None:
    """Forget a deleted user: the invitations they created go, the ones they
    used stay, used by nobody."""
    for invitation in list(row.invitations):
        if invitation.created_by == user_id:
            row.invitations.remove(invitation)
        elif invitation.used_by == user_id:
            invitation.used_by = None


class PostgresPlaygroupRepository(PostgresRepository, PlaygroupRepository):

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def get_by_id(self, playgroup_id: uuid.UUID) -> PlayGroupDb | None:
        async with self._db() as session:
            row = await session.get(PlayGroupTable, playgroup_id)
        return _orm_to_pydantic(row) if row else None

    async def get_by_invite_code(self, invite_code: str) -> PlayGroupDb | None:
        # a group that has an invitation with this code not used yet
        async with self._db() as session:
            result = await session.execute(
                select(PlayGroupTable)
                .where(
                    exists().where(
                        PlayGroupInvitationTable.playgroup_id == PlayGroupTable.id,
                        PlayGroupInvitationTable.code == invite_code,
                        PlayGroupInvitationTable.used.is_(False),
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
        async with self._db() as session:
            result = await session.execute(
                select(PlayGroupTable)
                .where(
                    exists().where(
                        PlayGroupMemberTable.playgroup_id == PlayGroupTable.id,
                        PlayGroupMemberTable.user_id == user_id,
                    )
                )
                .limit(limit)
            )
            rows = result.scalars().all()
        return [_orm_to_pydantic(row) for row in rows]

    async def users_share_a_group(self, user_a: uuid.UUID, user_b: uuid.UUID) -> bool:
        async with self._db() as session:
            result = await session.execute(
                select(PlayGroupTable.id)
                .where(
                    exists().where(
                        PlayGroupMemberTable.playgroup_id == PlayGroupTable.id,
                        PlayGroupMemberTable.user_id == user_a,
                    )
                )
                .where(
                    exists().where(
                        PlayGroupMemberTable.playgroup_id == PlayGroupTable.id,
                        PlayGroupMemberTable.user_id == user_b,
                    )
                )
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
                members=[_member_row(m) for m in group.members],
                invitations=[_invitation_row(i) for i in group.invitations],
            )
            session.add(row)

    async def update(self, group_id: uuid.UUID, update_data: UpdatePlayGroupDb) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, group_id)
            row.name = update_data.name

    # ------------------------------------------------------------------
    # Members and invitations
    # ------------------------------------------------------------------

    async def add_invitation(
        self, group_id: uuid.UUID, invitation: PlayGroupInvitationDb
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, group_id, for_update=True)
            row.invitations.append(_invitation_row(invitation))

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
            invitation = next(
                (i for i in row.invitations if i.code == invite_code and not i.used), None
            )
            if invitation is None:
                raise ValueError(f"Invite code '{invite_code}' not found or already used.")
            invitation.used = True
            invitation.used_by = added_by_user_id

            # Add the new member
            row.members.append(_member_row(member))

    async def add_member_direct(self, group_id: uuid.UUID, member: PlayGroupMemberDb) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, group_id, for_update=True)
            row.members.append(_member_row(member))

    async def remove_playgroups_member(
        self, group_id: uuid.UUID, user_id: uuid.UUID
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, group_id, for_update=True)
            for member in [m for m in row.members if m.user_id == user_id]:
                row.members.remove(member)

    async def promote_admin_playgroups_member(
        self, group_id: uuid.UUID, user_id: uuid.UUID
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, group_id, for_update=True)
            member = next((m for m in row.members if m.user_id == user_id), None)
            if member is None:
                raise ValueError(f"User {user_id} is not a member of group {group_id}.")
            member.role = PlayGroupMemberRole.ROLE_ADMIN.value

    async def update_member_color(
        self, group_id: uuid.UUID, user_id: uuid.UUID, preferred_color: str
    ) -> None:
        async with self._db() as session:
            row = await _get_or_404(session, group_id, for_update=True)
            member = next((m for m in row.members if m.user_id == user_id), None)
            if member is not None:
                member.preferred_color = preferred_color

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

            for member in [m for m in row.members if m.user_id == user_id]:
                row.members.remove(member)
            _drop_invitations_of(row, user_id)

            if not row.members:
                return None
            admins = [m for m in row.members if m.role == PlayGroupMemberRole.ROLE_ADMIN.value]
            if not admins:
                # the longest-standing member takes over
                oldest = min(row.members, key=lambda m: (m.joined_at, str(m.user_id)))
                oldest.role = PlayGroupMemberRole.ROLE_ADMIN.value
                admins = [oldest]
            owner = admins[0].user_id
            if row.created_by == user_id:
                row.created_by = owner
            return owner

    async def scrub_user_traces(self, user_id: uuid.UUID) -> List[uuid.UUID]:
        async with self._db() as session:
            result = await session.execute(
                select(PlayGroupTable.id).where(
                    or_(
                        PlayGroupTable.created_by == user_id,
                        exists().where(
                            PlayGroupInvitationTable.playgroup_id == PlayGroupTable.id,
                            or_(
                                PlayGroupInvitationTable.created_by == user_id,
                                PlayGroupInvitationTable.used_by == user_id,
                            ),
                        ),
                    )
                )
            )
            group_ids = list(result.scalars().all())

        empty: List[uuid.UUID] = []
        for group_id in group_ids:
            async with self._db() as session:
                row = await _get_or_404(session, group_id, for_update=True)
                _drop_invitations_of(row, user_id)
                if not row.members:
                    empty.append(group_id)
                elif row.created_by == user_id:
                    admins = [
                        m for m in row.members
                        if m.role == PlayGroupMemberRole.ROLE_ADMIN.value
                    ]
                    row.created_by = (admins or row.members)[0].user_id
        return empty
