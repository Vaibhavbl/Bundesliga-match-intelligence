
-- BUNDESLIGA MATCH INTELLIGENCE
-- Remaining SQL Analysis

-- 1. Late goals after 85 minutes
SELECT
    fm.match_id,
    fm.team1_name,
    fm.team2_name,
    fg.match_minute,
    fg.goal_getter_name,
    fg.scoring_team_id
FROM fact_goal fg
JOIN fact_match fm ON fm.match_id = fg.match_id
WHERE fg.match_minute >= 86
ORDER BY fg.match_minute DESC;

-- 2. Top 10 goal scorers and penalty share
SELECT
    goal_getter_name,
    COUNT(*) AS total_goals,
    COUNT(*) FILTER (WHERE is_penalty = TRUE) AS penalty_goals,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE is_penalty = TRUE)
        / NULLIF(COUNT(*), 0), 2
    ) AS penalty_percentage
FROM fact_goal
WHERE goal_getter_name IS NOT NULL
  AND COALESCE(is_own_goal, FALSE) = FALSE
GROUP BY goal_getter_name
ORDER BY total_goals DESC
LIMIT 10;

-- 3. Matches with largest final goal difference
SELECT
    match_id,
    league_name,
    league_season,
    team1_name,
    team2_name,
    team1_score,
    team2_score,
    ABS(team1_score - team2_score) AS goal_difference
FROM fact_match
WHERE match_finished = TRUE
  AND team1_score IS NOT NULL
  AND team2_score IS NOT NULL
ORDER BY goal_difference DESC
LIMIT 10;

-- 4. Goals by 15-minute interval
SELECT
    CASE
        WHEN match_minute BETWEEN 0 AND 15 THEN '00-15'
        WHEN match_minute BETWEEN 16 AND 30 THEN '16-30'
        WHEN match_minute BETWEEN 31 AND 45 THEN '31-45'
        WHEN match_minute BETWEEN 46 AND 60 THEN '46-60'
        WHEN match_minute BETWEEN 61 AND 75 THEN '61-75'
        ELSE '76+'
    END AS time_interval,
    COUNT(*) AS total_goals
FROM fact_goal
WHERE COALESCE(is_own_goal, FALSE) = FALSE
GROUP BY 1
ORDER BY 1;

-- 5. Matches where goal event count differs from final score
WITH goal_counts AS (
    SELECT match_id, COUNT(*) AS recorded_goals
    FROM fact_goal
    GROUP BY match_id
)
SELECT
    fm.match_id,
    fm.team1_name,
    fm.team2_name,
    fm.team1_score + fm.team2_score AS actual_goals,
    COALESCE(gc.recorded_goals, 0) AS recorded_goals
FROM fact_match fm
LEFT JOIN goal_counts gc ON gc.match_id = fm.match_id
WHERE fm.match_finished = TRUE
  AND COALESCE(gc.recorded_goals, 0)
      <> fm.team1_score + fm.team2_score;

-- 6. Average stadium attendance
SELECT
    dv.venue_name,
    COUNT(*) AS matches_played,
    ROUND(AVG(fm.attendance), 0) AS average_attendance
FROM fact_match fm
JOIN dim_venue dv ON dv.venue_id = fm.venue_id
WHERE fm.attendance IS NOT NULL
GROUP BY dv.venue_name
ORDER BY average_attendance DESC;

-- 7. Attendance and home points correlation
WITH home_points AS (
    SELECT
        attendance,
        CASE
            WHEN team1_score > team2_score THEN 3
            WHEN team1_score = team2_score THEN 1
            ELSE 0
        END AS home_points
    FROM fact_match
    WHERE attendance IS NOT NULL
      AND team1_score IS NOT NULL
      AND team2_score IS NOT NULL
      AND match_finished = TRUE
)
SELECT
    CORR(attendance, home_points) AS attendance_home_points_correlation,
    COUNT(*) AS matches_analyzed
FROM home_points;

-- 8. Home, draw and away percentages by season
SELECT
    league_season,
    COUNT(*) AS total_matches,
    ROUND(100.0 * COUNT(*) FILTER (
        WHERE team1_score > team2_score
    ) / COUNT(*), 2) AS home_win_percentage,
    ROUND(100.0 * COUNT(*) FILTER (
        WHERE team1_score = team2_score
    ) / COUNT(*), 2) AS draw_percentage,
    ROUND(100.0 * COUNT(*) FILTER (
        WHERE team1_score < team2_score
    ) / COUNT(*), 2) AS away_win_percentage
FROM fact_match
WHERE match_finished = TRUE
  AND team1_score IS NOT NULL
  AND team2_score IS NOT NULL
GROUP BY league_season
ORDER BY league_season;

-- 9. Goals per match by season
SELECT
    league_season,
    COUNT(*) AS matches,
    ROUND(AVG(team1_score + team2_score), 2) AS average_goals
FROM fact_match
WHERE match_finished = TRUE
  AND team1_score IS NOT NULL
  AND team2_score IS NOT NULL
GROUP BY league_season
ORDER BY league_season;

-- 10. Highest scoring matches
SELECT
    match_id,
    league_season,
    team1_name,
    team2_name,
    team1_score,
    team2_score,
    team1_score + team2_score AS total_goals
FROM fact_match
WHERE match_finished = TRUE
  AND team1_score IS NOT NULL
  AND team2_score IS NOT NULL
ORDER BY total_goals DESC
LIMIT 10;

-- 11. Match results by league and season
SELECT
    league_name,
    league_season,
    COUNT(*) AS matches,
    SUM(CASE WHEN team1_score > team2_score THEN 1 ELSE 0 END)
        AS home_wins,
    SUM(CASE WHEN team1_score = team2_score THEN 1 ELSE 0 END)
        AS draws,
    SUM(CASE WHEN team1_score < team2_score THEN 1 ELSE 0 END)
        AS away_wins
FROM fact_match
WHERE match_finished = TRUE
  AND team1_score IS NOT NULL
  AND team2_score IS NOT NULL
GROUP BY league_name, league_season
ORDER BY league_season, league_name;

-- 12. Top scoring teams
SELECT
    team_name,
    SUM(goals_scored) AS total_goals
FROM (
    SELECT team1_name AS team_name,
           SUM(team1_score) AS goals_scored
    FROM fact_match
    WHERE match_finished = TRUE
    GROUP BY team1_name

    UNION ALL

    SELECT team2_name AS team_name,
           SUM(team2_score) AS goals_scored
    FROM fact_match
    WHERE match_finished = TRUE
    GROUP BY team2_name
) teams
GROUP BY team_name
ORDER BY total_goals DESC
LIMIT 10;

-- 13. Top 10 scorers per season
SELECT *
FROM (
    SELECT
        fm.league_season,
        fg.goal_getter_name,
        COUNT(*) AS goals,
        RANK() OVER (
            PARTITION BY fm.league_season
            ORDER BY COUNT(*) DESC
        ) AS scorer_rank
    FROM fact_goal fg
    JOIN fact_match fm ON fm.match_id = fg.match_id
    WHERE fg.goal_getter_name IS NOT NULL
      AND COALESCE(fg.is_own_goal, FALSE) = FALSE
    GROUP BY fm.league_season, fg.goal_getter_name
) ranked
WHERE scorer_rank <= 10
ORDER BY league_season, scorer_rank;

-- 14. Index for match lookup performance
CREATE INDEX IF NOT EXISTS idx_fact_match_season
ON fact_match (league_season);

CREATE INDEX IF NOT EXISTS idx_fact_goal_match
ON fact_goal (match_id);

ANALYZE fact_match;
ANALYZE fact_goal;