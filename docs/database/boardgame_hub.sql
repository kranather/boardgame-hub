--Crea utente e poi 
GRANT ALL PRIVILEGES ON DATABASE boardgame_hub_dev TO bgg_dev;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO bgg_dev;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO bgg_dev;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT ALL ON TABLES TO bgg_dev;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT ALL ON SEQUENCES TO bgg_dev;
GRANT USAGE ON SCHEMA public TO bgg_dev;
GRANT CREATE ON SCHEMA public TO bgg_dev;
commit

---


-- Crea il database (da fare una volta sola, come sa da psql con utente postgres)
CREATE DATABASE boardgame_hub_dev;

-- Users
CREATE TABLE users (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email               VARCHAR(255) NOT NULL UNIQUE,
    password_hash       VARCHAR(255)
    nickname            VARCHAR(100) NOT NULL UNIQUE,
    avatar_url          VARCHAR(500),
    theme_preference    VARCHAR(50) NOT NULL DEFAULT 'dark',
    bgg_username        VARCHAR(100),
    is_email_verified   BOOLEAN NOT NULL DEFAULT FALSE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- OAuth accounts collegati all'utente
CREATE TABLE users_oauth_accounts (
    user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    provider    VARCHAR(50) NOT NULL,
    provider_id VARCHAR(255) NOT NULL,
    email       VARCHAR(255) NOT NULL,
    PRIMARY KEY (user_id, provider)
);

-- Notification settings (user_id è PK e FK: relazione 1:1 senza circolarità)
CREATE TABLE users_notification_settings (
    user_id         UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    email_enabled   BOOLEAN NOT NULL DEFAULT FALSE,
    in_app_enabled  BOOLEAN NOT NULL DEFAULT FALSE
);