-- Can the app role read and write every table? (read-only query)
-- Run after every `alembic upgrade head` on a server database:
--   psql -h 192.168.1.106 -U boardgame_hub_migrations -d boardgame_hub \
--        -v app=boardgame_hub_app -f docs/database/check_app_privileges.sql
--
-- Expected: the first query returns at least one table (the schema exists),
-- every other query returns NO rows.

\set ON_ERROR_STOP on

-- Tables of the schema (if 0: the migrations have not run yet)
SELECT count(*) AS tables
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p');

-- Missing table privileges. alembic_version is excluded: the app does not
-- need it. has_table_privilege with a list would answer "any of them", so
-- each privilege is checked on its own.
SELECT c.relname AS table_name, p.privilege AS missing
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
CROSS JOIN (VALUES ('SELECT'), ('INSERT'), ('UPDATE'), ('DELETE')) AS p(privilege)
WHERE n.nspname = 'public'
  AND c.relkind IN ('r', 'p')
  AND c.relname <> 'alembic_version'
  AND NOT has_table_privilege(:'app', c.oid, p.privilege)
ORDER BY 1, 2;

-- Missing sequence privileges
SELECT c.relname AS sequence_name, p.privilege AS missing
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
CROSS JOIN (VALUES ('USAGE'), ('SELECT')) AS p(privilege)
WHERE n.nspname = 'public'
  AND c.relkind = 'S'
  AND NOT has_sequence_privilege(:'app', c.oid, p.privilege)
ORDER BY 1, 2;

-- Rights the app role must NOT have: creating objects in the schema or
-- owning tables (only the migrations role changes the schema)
SELECT 'CREATE on schema public' AS unexpected
WHERE has_schema_privilege(:'app', 'public', 'CREATE')
UNION ALL
SELECT 'owns table ' || c.relname
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND pg_get_userbyid(c.relowner) = :'app';
