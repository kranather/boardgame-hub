-- Database and roles of one BoardGame Hub environment (PostgreSQL 15).
-- docs/database/README.md explains when and how to run it.
--
-- Two roles per environment, named after docs/ENVIRONMENTS.md
-- (production: no suffix; testing: _test or the existing _testing; development: _dev):
--   :migrations  creates and alters the schema (alembic, DATABASE_URL_MIGRATIONS)
--   :app         reads and writes data only (the backend, DATABASE_URL_APP)
--
-- Run once, as a superuser, with psql (the values are an example: production):
--   psql -h 192.168.1.106 -U postgres \
--        -v db=boardgame_hub \
--        -v migrations=boardgame_hub_migrations \
--        -v app=boardgame_hub_app \
--        -f docs/database/boardgame_hub.sql
--
-- No passwords in this file: \password asks for them and sends them hashed,
-- so they end up neither here nor in the shell history.
-- The schema is NOT created here: the first `alembic upgrade head` creates it.

\set ON_ERROR_STOP on

-- 1. Roles -------------------------------------------------------------------
CREATE ROLE :"migrations" LOGIN;
CREATE ROLE :"app" LOGIN;
\password :migrations
\password :app

-- 2. Database ------------------------------------------------------------------
CREATE DATABASE :"db" OWNER postgres ENCODING 'UTF8'
    LC_COLLATE 'C' LC_CTYPE 'C' TEMPLATE template0;

-- Only the two roles may connect (PUBLIC has CONNECT and TEMP by default).
REVOKE ALL ON DATABASE :"db" FROM PUBLIC;
GRANT CONNECT, CREATE, TEMP ON DATABASE :"db" TO :"migrations";
GRANT CONNECT ON DATABASE :"db" TO :"app";

-- 3. Schema public (inside the new database) -------------------------------------
\connect :"db"

GRANT USAGE, CREATE ON SCHEMA public TO :"migrations";
GRANT USAGE ON SCHEMA public TO :"app";

-- Tables and sequences are created by the migrations role: the app role gets
-- its rights on them automatically. FOR ROLE is essential: without it the
-- default privileges apply only to objects created by whoever runs this file
-- (postgres), not to those created by alembic.
ALTER DEFAULT PRIVILEGES FOR ROLE :"migrations" IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO :"app";
ALTER DEFAULT PRIVILEGES FOR ROLE :"migrations" IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO :"app";

-- 4. Next steps (docs/database/README.md) -----------------------------------------
--   alembic upgrade head    with DATABASE_URL_MIGRATIONS and DATABASE_URL_APP set
--   check_app_privileges.sql   must return no rows
