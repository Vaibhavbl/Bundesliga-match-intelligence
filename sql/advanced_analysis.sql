
-- =========================================
-- 1. LONGEST UNBEATEN STREAK
-- =========================================

WITH team_matches AS (
    SELECT
        team1_id AS team_id,
        team1_name AS team_name,
        match_date,
        match_id,
        CASE
            WHEN team1_score > team2_score THEN 1
            WHEN team1_score = team2_score THEN 1
            ELSE 0
        END AS unbeaten
    FROM fact_match
    WHERE match_finished = TRUE

    UNION ALL

    SELECT
        team2_id,
        team2_name,
        match_date,
        match_id,
        CASE
            WHEN team2_score > team1_score THEN 1
            WHEN team2_score = team1_score THEN 1
            ELSE 0
        END
    FROM fact_match
    WHERE match_finished = TRUE
),
streak_groups AS (
    SELECT *,
        SUM(CASE WHEN unbeaten = 0 THEN 1 ELSE 0 END)
        OVER (
            PARTITION BY team_id
            ORDER BY match_date, match_id
        ) AS streak_group
    FROM team_matches
),
streaks AS (
    SELECT
        team_name,
        COUNT(*) AS unbeaten_matches
    FROM streak_groups
    WHERE unbeaten = 1
    GROUP BY team_id, team_name, streak_group
)
SELECT *
FROM streaks
ORDER BY unbeaten_matches DESC
LIMIT 10;

-- =========================================
-- 2. ROLLING LAST FIVE MATCH POINTS
-- =========================================

WITH team_matches AS (
    SELECT
        team1_id AS team_id,
        team1_name AS team_name,
        match_date,
        match_id,
        CASE
            WHEN team1_score > team2_score THEN 3
            WHEN team1_score = team2_score THEN 1
            ELSE 0
        END AS points
    FROM fact_match
    WHERE match_finished = TRUE

    UNION ALL

    SELECT
        team2_id,
        team2_name,
        match_date,
        match_id,
        CASE
            WHEN team2_score > team1_score THEN 3
            WHEN team2_score = team1_score THEN 1
            ELSE 0
        END
    FROM fact_match
    WHERE match_finished = TRUE
)
SELECT
    team_name,
    match_date,
    points,
    SUM(points) OVER (
        PARTITION BY team_id
        ORDER BY match_date, match_id
        ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
    ) AS last_five_points
FROM team_matches
ORDER BY match_date DESC
LIMIT 30;

-- =========================================
-- 3. TOP 10 ELO RATINGS
-- =========================================

SELECT
    team_name,
    elo_rating
FROM elo_rating
ORDER BY elo_rating DESC
LIMIT 10;

-- =========================================
-- 4. ELO FAVOURITE WIN PERCENTAGE
-- =========================================

WITH match_ratings AS (
    SELECT
        m.match_id,
        m.team1_name,
        m.team2_name,
        m.team1_score,
        m.team2_score,
        e1.elo_rating AS home_elo,
        e2.elo_rating AS away_elo
    FROM fact_match m
    JOIN elo_rating e1
        ON m.team1_id = e1.team_id
    JOIN elo_rating e2
        ON m.team2_id = e2.team_id
    WHERE m.match_finished = TRUE
      AND m.team1_score IS NOT NULL
      AND m.team2_score IS NOT NULL
),
favourites AS (
    SELECT *,
        CASE
            WHEN home_elo >= away_elo THEN 'HOME'
            ELSE 'AWAY'
        END AS favourite
    FROM match_ratings
)
SELECT
    favourite,
    COUNT(*) AS total_matches,
    ROUND(
        100.0 * SUM(
            CASE
                WHEN favourite = 'HOME'
                     AND team1_score > team2_score THEN 1
                WHEN favourite = 'AWAY'
                     AND team2_score > team1_score THEN 1
                ELSE 0
            END
        ) / COUNT(*), 2
    ) AS favourite_win_percentage
FROM favourites
GROUP BY favourite;