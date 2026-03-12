-- Migration 001: Initial schema
-- Таблицы создаются автоматически ботом при старте (create_tables в main.py).
-- Этот файл — справочник схемы и резервный вариант для ручного запуска.

CREATE TABLE IF NOT EXISTS users (
    id          BIGINT PRIMARY KEY,          -- Telegram user ID
    username    VARCHAR(64),
    first_name  VARCHAR(128),
    last_name   VARCHAR(128),
    is_premium  BOOLEAN DEFAULT FALSE,
    ally_code   VARCHAR(20),
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS swgoh_profiles (
    id              BIGSERIAL PRIMARY KEY,
    ally_code       VARCHAR(20) UNIQUE NOT NULL,
    player_name     VARCHAR(128),

    gp              INTEGER DEFAULT 0,
    gp_characters   INTEGER DEFAULT 0,
    gp_ships        INTEGER DEFAULT 0,

    characters      INTEGER DEFAULT 0,
    ships           INTEGER DEFAULT 0,

    zetas           INTEGER DEFAULT 0,
    omicrons        INTEGER DEFAULT 0,
    datacrons       INTEGER DEFAULT 0,

    total_relics    INTEGER DEFAULT 0,
    relic_low       INTEGER DEFAULT 0,
    relic_high      INTEGER DEFAULT 0,

    squad_rank      INTEGER,
    fleet_rank      INTEGER,
    skill_rating    INTEGER,

    top_chars       VARCHAR(1024),
    top_ships       VARCHAR(1024),
    game_stage      VARCHAR(16),
    legends         VARCHAR(512),

    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN NEW.updated_at = NOW(); RETURN NEW; END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE TRIGGER users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE OR REPLACE TRIGGER swgoh_profiles_updated_at
    BEFORE UPDATE ON swgoh_profiles
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();