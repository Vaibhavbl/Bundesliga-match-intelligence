
import os
import numpy as np
from datetime import datetime
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()

DB_URL = (
    f"postgresql+psycopg2://{os.getenv('DB_USER')}:"
    f"{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:"
    f"{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
)

engine = create_engine(DB_URL)

# Configuration
SEASON = 2024
AS_OF_MATCHDAY = 20
SIMULATIONS = 10000
K_FACTOR = 20
HOME_ADVANTAGE = 60

np.random.seed(42)


def expected_score(a, b):
    return 1 / (1 + 10 ** ((b - a) / 400))


def goal_multiplier(diff):
    if diff == 0:
        return 1
    return np.log(diff + 1) * 2.2 / (2.2)


def update_elo(ratings, match):
    h, a, hg, ag = match

    ratings.setdefault(h, 1500)
    ratings.setdefault(a, 1500)

    rh, ra = ratings[h], ratings[a]

    eh = expected_score(rh + HOME_ADVANTAGE, ra)
    ea = 1 - eh

    if hg > ag:
        sh, sa = 1, 0
    elif hg < ag:
        sh, sa = 0, 1
    else:
        sh, sa = 0.5, 0.5

    multiplier = goal_multiplier(abs(hg - ag))

    ratings[h] = rh + K_FACTOR * multiplier * (sh - eh)
    ratings[a] = ra + K_FACTOR * multiplier * (sa - ea)


# Prepare results table
with engine.begin() as conn:
    conn.execute(text("""
        ALTER TABLE sim_results
        ADD COLUMN IF NOT EXISTS as_of_matchday INTEGER,
        ADD COLUMN IF NOT EXISTS n_sims INTEGER,
        ADD COLUMN IF NOT EXISTS run_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    """))

for league in ["bl1", "bl2"]:

    print(f"\nProcessing {league.upper()}...")

    with engine.connect() as conn:

        previous_matches = conn.execute(text("""
            SELECT team1_id, team2_id,
                   team1_score, team2_score
            FROM fact_match
            WHERE league_code = :league
              AND (
                    league_season < :season
                    OR (
                        league_season = :season
                        AND matchday_id <= :matchday
                    )
              )
              AND match_finished = TRUE
              AND team1_score IS NOT NULL
              AND team2_score IS NOT NULL
            ORDER BY match_date, match_id
        """), {
            "league": league,
            "season": SEASON,
            "matchday": AS_OF_MATCHDAY
        }).fetchall()

        fixtures = conn.execute(text("""
            SELECT matchday_id,
                   team1_id, team1_name,
                   team2_id, team2_name
            FROM fact_match
            WHERE league_code = :league
              AND league_season = :season
              AND matchday_id > :matchday
            ORDER BY matchday_id, match_date, match_id
        """), {
            "league": league,
            "season": SEASON,
            "matchday": AS_OF_MATCHDAY
        }).fetchall()

        season_matches = conn.execute(text("""
            SELECT DISTINCT team1_id, team1_name,
                            team2_id, team2_name
            FROM fact_match
            WHERE league_code = :league
              AND league_season = :season
        """), {
            "league": league,
            "season": SEASON
        }).fetchall()

        goal_averages = conn.execute(text("""
            SELECT AVG(team1_score) AS home_avg,
                   AVG(team2_score) AS away_avg
            FROM fact_match
            WHERE league_code = :league
              AND league_season < :season
              AND match_finished = TRUE
              AND team1_score IS NOT NULL
              AND team2_score IS NOT NULL
        """), {
            "league": league,
            "season": SEASON
        }).first()

    if not fixtures or not season_matches:
        print("No remaining fixtures found.")
        continue

    if not previous_matches:
        print("Insufficient historical matches.")
        continue

    # Team information
    teams = {}

    for row in season_matches:
        teams[row[0]] = row[1]
        teams[row[2]] = row[3]

    team_ids = list(teams.keys())
    index = {team: i for i, team in enumerate(team_ids)}
    n = len(team_ids)

    # Calculate Elo using only matches played by the selected date
    ratings = {}

    for match in previous_matches:
        update_elo(ratings, match)

    for team in team_ids:
        ratings.setdefault(team, 1500)

    # Calculate points already earned in selected season
    actual_points = np.zeros(n, dtype=np.int32)

    for row in previous_matches:
        # Only current-season matches contribute to current standings
        # Historical training matches are excluded below.
        pass

    with engine.connect() as conn:
        current_results = conn.execute(text("""
            SELECT team1_id, team2_id,
                   team1_score, team2_score
            FROM fact_match
            WHERE league_code = :league
              AND league_season = :season
              AND matchday_id <= :matchday
              AND match_finished = TRUE
        """), {
            "league": league,
            "season": SEASON,
            "matchday": AS_OF_MATCHDAY
        }).fetchall()

    for row in current_results:
        h, a, hg, ag = row

        if h not in index or a not in index:
            continue

        if hg > ag:
            actual_points[index[h]] += 3
        elif hg < ag:
            actual_points[index[a]] += 3
        else:
            actual_points[index[h]] += 1
            actual_points[index[a]] += 1

    # Historical goal averages
    home_avg = float(goal_averages.home_avg or 1.4)
    away_avg = float(goal_averages.away_avg or 1.2)

    # Initialize simulated league tables
    points = np.tile(actual_points, (SIMULATIONS, 1))

    # Simulate remaining matches
    for fixture in fixtures:

        _, home_id, home_name, away_id, away_name = fixture

        if home_id not in index or away_id not in index:
            continue

        rating_diff = (
            ratings[home_id] + HOME_ADVANTAGE
            - ratings[away_id]
        )

        home_lambda = np.clip(
            home_avg * 10 ** (rating_diff / 1600),
            0.2, 4.5
        )

        away_lambda = np.clip(
            away_avg * 10 ** (-rating_diff / 1600),
            0.2, 4.5
        )

        hg = np.random.poisson(home_lambda, SIMULATIONS)
        ag = np.random.poisson(away_lambda, SIMULATIONS)

        h = index[home_id]
        a = index[away_id]

        points[:, h] += np.where(
            hg > ag, 3, np.where(hg == ag, 1, 0)
        )

        points[:, a] += np.where(
            ag > hg, 3, np.where(ag == hg, 1, 0)
        )

    # Random tie-break treatment for equal simulated points
    tie_break = np.random.random(points.shape) * 0.0001
    rankings = np.argsort(-(points + tie_break), axis=1)

    positions = np.empty_like(rankings)

    np.put_along_axis(
        positions,
        rankings,
        np.arange(n)[None, :],
        axis=1
    )

    results = []

    for team_id in team_ids:

        i = index[team_id]

        results.append({
            "league": league,
            "season": SEASON,
            "team_id": team_id,
            "team_name": teams[team_id],
            "expected_points": round(float(np.mean(points[:, i])), 2),
            "title_probability": round(
                float(np.mean(positions[:, i] == 0) * 100), 4
            ),
            "top4_probability": round(
                float(np.mean(positions[:, i] < 4) * 100), 4
            ),
            "relegation_probability": round(
                float(np.mean(positions[:, i] >= n - 3) * 100), 4
            ),
            "as_of_matchday": AS_OF_MATCHDAY,
            "n_sims": SIMULATIONS
        })

    # Save results
    with engine.begin() as conn:

        conn.execute(text("""
            DELETE FROM sim_results
            WHERE league_code = :league
              AND league_season = :season
        """), {
            "league": league,
            "season": SEASON
        })

        conn.execute(text("""
            INSERT INTO sim_results (
                league_code, league_season, team_id, team_name,
                expected_points, title_probability,
                top4_probability, relegation_probability,
                as_of_matchday, n_sims, run_at
            )
            VALUES (
                :league, :season, :team_id, :team_name,
                :expected_points, :title_probability,
                :top4_probability, :relegation_probability,
                :as_of_matchday, :n_sims, CURRENT_TIMESTAMP
            )
        """), results)

    print("\nSimulation completed:", league.upper())
    print("Teams:", n)
    print("Remaining fixtures:", len(fixtures))
    print("Simulations:", SIMULATIONS)

    print("\nTop five title contenders:")

    for team in sorted(
        results,
        key=lambda x: x["title_probability"],
        reverse=True
    )[:5]:

        print(
            team["team_name"],
            round(team["title_probability"], 2), "%"
        )

print("\nALL MONTE CARLO SIMULATIONS COMPLETED!")
