"""the polls of a session become tables: polls, options and votes

Revision ID: 2b3c4d5e6f7a
Revises: 1a2b3c4d5e6f
Create Date: 2026-12-04

gamesessions.date_poll and gamesessions.game_poll were JSONB objects
{id, poll_type, options[], votes[]} (F6-01c). Now:

    session_polls  id, gamesession_id, poll_type ('date' | 'boardgame');
                   at most one of each kind per session
    poll_options   id, poll_id, position, option_date + option_time (a day)
                   or boardgame_id + expansion_ids (a game)
    poll_votes     (option_id, user_id) primary key, expansion_ids, voted_at

with foreign keys (a deleted session takes its polls, a deleted poll its
options, a deleted option or user its votes), checks on the kind of poll and
on what an option is, and an index on the voter. The ids of polls and options
are kept: links and notifications that name them still work. The two JSONB
columns are dropped. The app role gets the tables through the default
privileges of 0f1a2b3c4d5e.

What cannot be copied is left out and counted in the log (no ids): a vote of
a user that no longer exists, a vote for an option that is not in the poll,
an option for a game that is not in the catalogue (with its votes). Read-only
check, to run before deploying (each column should be 0):

    WITH polls AS (
      SELECT id AS session_id, date_poll AS poll FROM gamesessions WHERE date_poll IS NOT NULL
      UNION ALL
      SELECT id, game_poll FROM gamesessions WHERE game_poll IS NOT NULL
    )
    SELECT
      (SELECT count(*) FROM polls, jsonb_array_elements(poll->'votes') v
        WHERE NOT EXISTS (SELECT 1 FROM users u WHERE u.id = (v->>'user_id')::uuid)) AS votes_without_user,
      (SELECT count(*) FROM polls, jsonb_array_elements(poll->'votes') v
        WHERE NOT EXISTS (SELECT 1 FROM jsonb_array_elements(poll->'options') o
                          WHERE o->>'id' = v->>'option_id')) AS votes_without_option,
      (SELECT count(*) FROM polls, jsonb_array_elements(poll->'options') o
        WHERE o ? 'boardgame_id'
          AND NOT EXISTS (SELECT 1 FROM boardgames b WHERE b.id = (o->>'boardgame_id')::uuid)) AS options_without_game;

downgrade() puts the polls back into the JSONB columns and drops the tables.
"""
import logging

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID


revision = "2b3c4d5e6f7a"
down_revision = "1a2b3c4d5e6f"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.runtime.migration")

ISO = 'YYYY-MM-DD"T"HH24:MI:SS.US"+00:00"'


def upgrade() -> None:
    op.create_table(
        "session_polls",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("gamesession_id", UUID(as_uuid=True), nullable=False),
        sa.Column("poll_type", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["gamesession_id"], ["gamesessions.id"], name="fk_session_polls_gamesession_id", ondelete="CASCADE"
        ),
        sa.CheckConstraint("poll_type IN ('date', 'boardgame')", name="ck_session_polls_poll_type"),
        sa.UniqueConstraint("gamesession_id", "poll_type", name="uq_session_polls_gamesession_id_poll_type"),
    )
    op.create_table(
        "poll_options",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("poll_id", UUID(as_uuid=True), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("option_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("option_time", sa.Time(), nullable=True),
        sa.Column("boardgame_id", UUID(as_uuid=True), nullable=True),
        sa.Column("expansion_ids", ARRAY(UUID(as_uuid=True)), nullable=False, server_default=sa.text("'{}'")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["poll_id"], ["session_polls.id"], name="fk_poll_options_poll_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["boardgame_id"], ["boardgames.id"], name="fk_poll_options_boardgame_id"),
        sa.CheckConstraint(
            "(option_date IS NOT NULL) <> (boardgame_id IS NOT NULL)", name="ck_poll_options_date_or_game"
        ),
    )
    op.create_index("ix_poll_options_poll_id", "poll_options", ["poll_id"])
    op.create_table(
        "poll_votes",
        sa.Column("option_id", UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("expansion_ids", ARRAY(UUID(as_uuid=True)), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("voted_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("option_id", "user_id"),
        sa.ForeignKeyConstraint(
            ["option_id"], ["poll_options.id"], name="fk_poll_votes_option_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_poll_votes_user_id", ondelete="CASCADE"),
    )
    op.create_index("ix_poll_votes_user_id", "poll_votes", ["user_id"])

    conn = op.get_bind()
    conn.execute(sa.text("""
        CREATE TEMPORARY TABLE old_polls ON COMMIT DROP AS
        SELECT id AS session_id, 'date' AS poll_type, date_poll AS poll
        FROM gamesessions WHERE date_poll IS NOT NULL AND jsonb_typeof(date_poll) = 'object'
        UNION ALL
        SELECT id, 'boardgame', game_poll
        FROM gamesessions WHERE game_poll IS NOT NULL AND jsonb_typeof(game_poll) = 'object'
    """))
    conn.execute(sa.text("""
        INSERT INTO session_polls (id, gamesession_id, poll_type)
        SELECT COALESCE((poll->>'id')::uuid, gen_random_uuid()), session_id, poll_type FROM old_polls
    """))
    conn.execute(sa.text("""
        INSERT INTO poll_options (id, poll_id, position, option_date, option_time, boardgame_id, expansion_ids)
        SELECT (o.value->>'id')::uuid, p.id, o.ordinality - 1,
               CASE WHEN op.poll_type = 'date' THEN (o.value->>'date')::timestamptz END,
               CASE WHEN op.poll_type = 'date' THEN (o.value->>'time')::time END,
               CASE WHEN op.poll_type = 'boardgame' THEN (o.value->>'boardgame_id')::uuid END,
               CASE WHEN op.poll_type = 'boardgame'
                    THEN ARRAY(SELECT jsonb_array_elements_text(COALESCE(o.value->'expansion_ids', '[]'))::uuid)
                    ELSE '{}' END
        FROM old_polls op
        JOIN session_polls p ON p.gamesession_id = op.session_id AND p.poll_type = op.poll_type
        CROSS JOIN LATERAL jsonb_array_elements(op.poll->'options') WITH ORDINALITY AS o(value, ordinality)
        WHERE op.poll_type = 'date'
           OR EXISTS (SELECT 1 FROM boardgames b WHERE b.id = (o.value->>'boardgame_id')::uuid)
        ON CONFLICT DO NOTHING
    """))
    conn.execute(sa.text("""
        INSERT INTO poll_votes (option_id, user_id, expansion_ids, voted_at)
        SELECT o.id, (v->>'user_id')::uuid,
               ARRAY(SELECT jsonb_array_elements_text(COALESCE(v->'expansion_ids', '[]'))::uuid),
               COALESCE((v->>'voted_at')::timestamptz, now())
        FROM old_polls op
        JOIN session_polls p ON p.gamesession_id = op.session_id AND p.poll_type = op.poll_type
        CROSS JOIN LATERAL jsonb_array_elements(op.poll->'votes') v
        JOIN poll_options o ON o.poll_id = p.id AND o.id = (v->>'option_id')::uuid
        WHERE EXISTS (SELECT 1 FROM users u WHERE u.id = (v->>'user_id')::uuid)
        ON CONFLICT DO NOTHING
    """))
    lost_options, lost_votes = conn.execute(sa.text("""
        SELECT
          (SELECT coalesce(sum(jsonb_array_length(poll->'options')), 0) FROM old_polls)
            - (SELECT count(*) FROM poll_options),
          (SELECT coalesce(sum(jsonb_array_length(poll->'votes')), 0) FROM old_polls)
            - (SELECT count(*) FROM poll_votes)
    """)).one()
    if lost_options or lost_votes:
        logger.warning(
            "F6-01c: %s option(s) and %s vote(s) that could not be copied were left out "
            "(a game no longer in the catalogue, a user no longer there, an option no longer in the poll)",
            lost_options, lost_votes,
        )

    op.drop_column("gamesessions", "date_poll")
    op.drop_column("gamesessions", "game_poll")


def downgrade() -> None:
    op.add_column("gamesessions", sa.Column("date_poll", JSONB(), nullable=True))
    op.add_column("gamesessions", sa.Column("game_poll", JSONB(), nullable=True))
    conn = op.get_bind()
    conn.execute(sa.text(f"""
        UPDATE gamesessions s SET date_poll = (
            SELECT jsonb_build_object(
                'id', p.id, 'poll_type', 'date',
                'options', coalesce((
                    SELECT jsonb_agg(jsonb_build_object(
                        'id', o.id,
                        'date', to_char(o.option_date AT TIME ZONE 'UTC', '{ISO}'),
                        'time', to_char(o.option_time, 'HH24:MI:SS')) ORDER BY o.position)
                    FROM poll_options o WHERE o.poll_id = p.id), '[]'::jsonb),
                'votes', coalesce((
                    SELECT jsonb_agg(jsonb_build_object(
                        'user_id', v.user_id, 'option_id', v.option_id, 'expansion_ids', '[]'::jsonb,
                        'voted_at', to_char(v.voted_at AT TIME ZONE 'UTC', '{ISO}')) ORDER BY v.voted_at)
                    FROM poll_options o JOIN poll_votes v ON v.option_id = o.id WHERE o.poll_id = p.id), '[]'::jsonb))
            FROM session_polls p WHERE p.gamesession_id = s.id AND p.poll_type = 'date')
    """))
    conn.execute(sa.text(f"""
        UPDATE gamesessions s SET game_poll = (
            SELECT jsonb_build_object(
                'id', p.id, 'poll_type', 'boardgame',
                'options', coalesce((
                    SELECT jsonb_agg(jsonb_build_object(
                        'id', o.id, 'boardgame_id', o.boardgame_id,
                        'expansion_ids', to_jsonb(o.expansion_ids)) ORDER BY o.position)
                    FROM poll_options o WHERE o.poll_id = p.id), '[]'::jsonb),
                'votes', coalesce((
                    SELECT jsonb_agg(jsonb_build_object(
                        'user_id', v.user_id, 'option_id', v.option_id,
                        'expansion_ids', to_jsonb(v.expansion_ids),
                        'voted_at', to_char(v.voted_at AT TIME ZONE 'UTC', '{ISO}')) ORDER BY v.voted_at)
                    FROM poll_options o JOIN poll_votes v ON v.option_id = o.id WHERE o.poll_id = p.id), '[]'::jsonb))
            FROM session_polls p WHERE p.gamesession_id = s.id AND p.poll_type = 'boardgame')
    """))
    for column in ("date_poll", "game_poll"):
        op.create_check_constraint(
            f"gamesessions_{column}_jsonb_type_chk",
            "gamesessions",
            f"{column} IS NULL OR jsonb_typeof({column}) = 'null' OR jsonb_typeof({column}) = 'object'",
        )
    op.drop_table("poll_votes")
    op.drop_table("poll_options")
    op.drop_table("session_polls")
