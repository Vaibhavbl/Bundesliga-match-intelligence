
import os
from pathlib import Path

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text, URL
from dotenv import load_dotenv

# ---------------- DATABASE CONNECTION ----------------

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

db_url = URL.create(
    drivername="postgresql+psycopg2",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=os.getenv("DB_NAME")
)

engine = create_engine(db_url)

st.set_page_config(
    page_title="Bundesliga Match Intelligence",
    page_icon="⚽",
    layout="wide"
)

def get_data(query, params=None):
    with engine.connect() as connection:
        return pd.read_sql_query(
            text(query), connection, params=params
        )

# ---------------- HEADER ----------------

st.title("⚽ Bundesliga Match Intelligence")
st.caption(
    "Sports Analytics | Match Analysis | Elo Ratings | Predictions | Simulations"
)

try:
    # ---------------- SIDEBAR ----------------

    st.sidebar.title("Dashboard Navigation")
    st.sidebar.write("Explore Bundesliga data and analytics.")

    # ---------------- OVERVIEW ----------------

    st.header("1. Project Overview")

    match_count = get_data(
        "SELECT COUNT(*) AS total FROM fact_match"
    ).iloc[0]["total"]

    goal_count = get_data(
        "SELECT COUNT(*) AS total FROM fact_goal"
    ).iloc[0]["total"]

    team_count = get_data("""
        SELECT COUNT(*) AS total FROM (
            SELECT team1_id AS team_id FROM fact_match
            UNION
            SELECT team2_id AS team_id FROM fact_match
        ) teams
    """).iloc[0]["total"]

    league_count = get_data("""
        SELECT COUNT(DISTINCT league_code) AS total
        FROM fact_match
    """).iloc[0]["total"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Matches", f"{match_count:,}")
    c2.metric("Total Goals", f"{goal_count:,}")
    c3.metric("Teams", team_count)
    c4.metric("Leagues", league_count)

    st.divider()

    # ---------------- SEASON ANALYSIS ----------------

    st.header("2. Season Analysis")

    league = st.selectbox(
        "Select League",
        ["bl1", "bl2"],
        format_func=lambda x: "Bundesliga 1" if x == "bl1"
        else "Bundesliga 2"
    )

    seasons = get_data("""
        SELECT DISTINCT league_season
        FROM fact_match
        WHERE league_code = :league
        ORDER BY league_season
    """, {"league": league})["league_season"].tolist()

    season = st.selectbox(
        "Select Season",
        seasons,
        index=len(seasons) - 1 if seasons else None
    )

    if season is not None:
        season_stats = get_data("""
            SELECT
                COUNT(*) AS matches,
                ROUND(AVG(team1_score + team2_score)::numeric, 2)
                    AS goals_per_match,
                ROUND(100.0 * SUM(
                    CASE WHEN team1_score > team2_score THEN 1 ELSE 0 END
                ) / NULLIF(COUNT(*), 0), 2) AS home_win_pct,
                ROUND(100.0 * SUM(
                    CASE WHEN team1_score = team2_score THEN 1 ELSE 0 END
                ) / NULLIF(COUNT(*), 0), 2) AS draw_pct,
                ROUND(100.0 * SUM(
                    CASE WHEN team1_score < team2_score THEN 1 ELSE 0 END
                ) / NULLIF(COUNT(*), 0), 2) AS away_win_pct
            FROM fact_match
            WHERE league_code = :league
              AND league_season = :season
              AND match_finished = TRUE
              AND team1_score IS NOT NULL
              AND team2_score IS NOT NULL
        """, {"league": league, "season": int(season)})

        if not season_stats.empty:
            row = season_stats.iloc[0]

            a, b, c, d = st.columns(4)
            a.metric("Matches", int(row["matches"]))
            b.metric("Goals per Match", row["goals_per_match"])
            c.metric("Home Wins", f'{row["home_win_pct"]}%')
            d.metric("Away Wins", f'{row["away_win_pct"]}%')

            st.write("Match Outcome Distribution")
            outcomes = pd.DataFrame({
                "Outcome": ["Home Win", "Draw", "Away Win"],
                "Percentage": [
                    row["home_win_pct"],
                    row["draw_pct"],
                    row["away_win_pct"]
                ]
            }).set_index("Outcome")

            st.bar_chart(outcomes)

            st.dataframe(season_stats, use_container_width=True)

    st.divider()

    # ---------------- TEAM STANDINGS ----------------

    st.header("3. Team Standings")

    standings = get_data("""
        WITH team_results AS (
            SELECT
                team1_id AS team_id,
                team1_name AS team_name,
                team1_score AS goals_for,
                team2_score AS goals_against,
                CASE WHEN team1_score > team2_score THEN 3
                     WHEN team1_score = team2_score THEN 1
                     ELSE 0 END AS points,
                CASE WHEN team1_score > team2_score THEN 1 ELSE 0 END AS wins,
                CASE WHEN team1_score = team2_score THEN 1 ELSE 0 END AS draws,
                CASE WHEN team1_score < team2_score THEN 1 ELSE 0 END AS losses
            FROM fact_match
            WHERE league_code = :league
              AND league_season = :season
              AND match_finished = TRUE
              AND team1_score IS NOT NULL
              AND team2_score IS NOT NULL

            UNION ALL

            SELECT
                team2_id,
                team2_name,
                team2_score,
                team1_score,
                CASE WHEN team2_score > team1_score THEN 3
                     WHEN team2_score = team1_score THEN 1
                     ELSE 0 END,
                CASE WHEN team2_score > team1_score THEN 1 ELSE 0 END,
                CASE WHEN team2_score = team1_score THEN 1 ELSE 0 END,
                CASE WHEN team2_score < team1_score THEN 1 ELSE 0 END
            FROM fact_match
            WHERE league_code = :league
              AND league_season = :season
              AND match_finished = TRUE
              AND team1_score IS NOT NULL
              AND team2_score IS NOT NULL
        )
        SELECT
            team_name AS "Team",
            COUNT(*) AS "Played",
            SUM(wins) AS "Wins",
            SUM(draws) AS "Draws",
            SUM(losses) AS "Losses",
            SUM(goals_for) AS "Goals For",
            SUM(goals_against) AS "Goals Against",
            SUM(goals_for - goals_against) AS "Goal Difference",
            SUM(points) AS "Points"
        FROM team_results
        GROUP BY team_id, team_name
        ORDER BY "Points" DESC, "Goal Difference" DESC
    """, {"league": league, "season": int(season)})

    st.dataframe(
        standings.reset_index(drop=True),
        use_container_width=True,
        hide_index=True
    )

    st.divider()

    # ---------------- ELO RATINGS ----------------

    st.header("4. Elo Ratings")

    elo = get_data("""
        SELECT team_name AS "Team",
               elo_rating AS "Elo Rating"
        FROM elo_rating
        ORDER BY elo_rating DESC
        LIMIT 10
    """)

    st.bar_chart(
        elo.set_index("Team")
    )

    st.dataframe(elo, use_container_width=True, hide_index=True)

    st.divider()

    # ---------------- MATCH PREDICTION ----------------

    st.header("5. Match Predictor")

    teams = get_data("""
        SELECT team_name, elo_rating
        FROM elo_rating
        ORDER BY team_name
    """)

    if not teams.empty:
        team_names = teams["team_name"].tolist()

        col1, col2 = st.columns(2)

        with col1:
            home_team = st.selectbox(
                "Select Home Team", team_names, key="home"
            )

        with col2:
            away_options = [t for t in team_names if t != home_team]
            away_team = st.selectbox(
                "Select Away Team", away_options, key="away"
            )

        if st.button("Predict Match"):
            home_rating = float(
                teams.loc[
                    teams["team_name"] == home_team,
                    "elo_rating"
                ].iloc[0]
            )

            away_rating = float(
                teams.loc[
                    teams["team_name"] == away_team,
                    "elo_rating"
                ].iloc[0]
            )

            adjusted_home = home_rating + 60

            home_strength = 1 / (
                1 + 10 ** ((away_rating - adjusted_home) / 400)
            )

            draw_probability = 0.26
            home_probability = home_strength * (1 - draw_probability)
            away_probability = (
                1 - home_strength
            ) * (1 - draw_probability)

            p1, p2, p3 = st.columns(3)
            p1.metric("Home Win", f"{home_probability * 100:.2f}%")
            p2.metric("Draw", f"{draw_probability * 100:.2f}%")
            p3.metric("Away Win", f"{away_probability * 100:.2f}%")

            st.caption(
                "Preliminary Elo-based estimate. Uses a fixed 26% draw "
                "probability and 60-point home advantage; not a calibrated "
                "match forecast."
            )

    st.divider()

    # ---------------- MONTE CARLO SIMULATION ----------------

    st.header("6. Monte Carlo Simulation")

    sim_seasons = get_data("""
        SELECT DISTINCT league_season
        FROM sim_results
        ORDER BY league_season
    """)["league_season"].tolist()

    if sim_seasons:
        sim_season = st.selectbox(
            "Simulation Season",
            sim_seasons,
            index=len(sim_seasons) - 1
        )

        sim_league = st.selectbox(
            "Simulation League",
            ["bl1", "bl2"],
            format_func=lambda x: "Bundesliga 1" if x == "bl1"
            else "Bundesliga 2"
        )

        simulation = get_data("""
            SELECT
                team_name AS "Team",
                expected_points AS "Expected Points",
                title_probability AS "Title Probability",
                top4_probability AS "Top 4 Probability",
                relegation_probability AS "Relegation Probability"
            FROM sim_results
            WHERE league_code = :league
              AND league_season = :season
            ORDER BY expected_points DESC
        """, {
            "league": sim_league,
            "season": int(sim_season)
        })

        if not simulation.empty:
            st.dataframe(
                simulation,
                use_container_width=True,
                hide_index=True
            )

            st.bar_chart(
                simulation.set_index("Team")[["Expected Points"]]
            )
        else:
            st.info("No simulation results for this selection.")
    else:
        st.info("Simulation results are not available yet.")

    st.divider()

    # ---------------- DATA HEALTH ----------------

    st.header("7. Data Health")

    dq = get_data("""
        SELECT check_name AS "Check",
               status AS "Status",
               failed_rows AS "Failed Rows",
               checked_at AS "Checked At"
        FROM dq_results
        ORDER BY check_id
    """)

    if not dq.empty:
        passed = int((dq["Status"] == "PASS").sum())
        failed = int((dq["Status"] == "FAIL").sum())

        d1, d2 = st.columns(2)
        d1.metric("Checks Passed", passed)
        d2.metric("Checks Failed", failed)

        st.dataframe(
            dq,
            use_container_width=True,
            hide_index=True
        )
    else:
        st.warning("No data quality results found.")

    st.divider()
    st.caption(
        "Bundesliga Match Intelligence | PostgreSQL + Python + Streamlit"
    )

except Exception as error:
    st.error("Dashboard encountered an error.")
    st.exception(error)
    st.info(
        "Check that PostgreSQL is running and the required project tables exist."
    )