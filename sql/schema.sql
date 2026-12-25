CREATE TABLE IF NOT EXISTS fact_goal (
    goal_id BIGINT PRIMARY KEY,
    match_id BIGINT NOT NULL,
    score_team1 INT,
    score_team2 INT,
    match_minute INT,
    goal_getter_id BIGINT,
    goal_getter_name TEXT,
    scoring_team_id BIGINT,
    is_penalty BOOLEAN,
    is_own_goal BOOLEAN,
    is_overtime BOOLEAN,
    comment TEXT
);
CREATE TABLE IF NOT EXISTS fact_match (
    match_id BIGINT PRIMARY KEY,
    match_date TIMESTAMP,
    league_name TEXT,
    league_season INT,
    team1_id BIGINT,
    team1_name TEXT,
    team2_id BIGINT,
    team2_name TEXT,
    match_finished BOOLEAN,
    team1_score INT,
    team2_score INT,
    attendance BIGINT
);