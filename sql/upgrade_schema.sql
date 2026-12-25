
-- Bundesliga Intelligence: Database Upgrade
-- Safe additions; existing fact_match and fact_goal are preserved.

CREATE TABLE IF NOT EXISTS dim_league (
    league_id SERIAL PRIMARY KEY,
    league_code VARCHAR(10) UNIQUE NOT NULL,
    league_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_team (
    team_id BIGINT PRIMARY KEY,
    team_name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS dim_venue (
    venue_id BIGSERIAL PRIMARY KEY,
    venue_name TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS table_validation (
    validation_id BIGSERIAL PRIMARY KEY,
    league_code VARCHAR(10),
    league_season INT,
    team_name TEXT,
    calculated_points INT,
    official_points INT,
    points_diff INT,
    validation_reason TEXT,
    checked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS elo_rating_history (
    rating_id BIGSERIAL PRIMARY KEY,
    team_id BIGINT REFERENCES dim_team(team_id),
    match_id BIGINT,
    rating_before NUMERIC(10,2),
    rating_after NUMERIC(10,2),
    k_factor NUMERIC(8,2),
    calculated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS etl_run_log (
    run_id BIGSERIAL PRIMARY KEY,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ended_at TIMESTAMP,
    status VARCHAR(20),
    rows_inserted INT DEFAULT 0,
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS dq_results (
    dq_id BIGSERIAL PRIMARY KEY,
    run_id BIGINT REFERENCES etl_run_log(run_id),
    rule_name TEXT NOT NULL,
    table_name TEXT,
    severity VARCHAR(10) CHECK (severity IN ('ERROR','WARN')),
    passed BOOLEAN,
    failed_rows INT DEFAULT 0,
    checked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Add missing simulation tracking fields safely.
ALTER TABLE sim_results
ADD COLUMN IF NOT EXISTS as_of_matchday INT;

ALTER TABLE sim_results
ADD COLUMN IF NOT EXISTS n_sims INT DEFAULT 10000;

ALTER TABLE sim_results
ADD COLUMN IF NOT EXISTS run_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;

-- Useful indexes
CREATE INDEX IF NOT EXISTS idx_match_season
ON fact_match(league_season, match_date);

CREATE INDEX IF NOT EXISTS idx_match_teams
ON fact_match(team1_id, team2_id);

CREATE INDEX IF NOT EXISTS idx_goal_match
ON fact_goal(match_id);

CREATE INDEX IF NOT EXISTS idx_goal_scorer
ON fact_goal(goal_getter_id);
