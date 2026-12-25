
import os
from pathlib import Path

import pytest
from dotenv import load_dotenv
from sqlalchemy import create_engine, text, URL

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

@pytest.fixture(scope="session")
def connection():
    conn = engine.connect()
    yield conn
    conn.close()

def test_01_database_connection(connection):
    result = connection.execute(text("SELECT 1")).scalar()
    assert result == 1

def test_02_fact_match_table_exists(connection):
    result = connection.execute(text(
        "SELECT to_regclass('public.fact_match')"
    )).scalar()
    assert result is not None

def test_03_match_records_exist(connection):
    count = connection.execute(text(
        "SELECT COUNT(*) FROM fact_match"
    )).scalar()
    assert count > 0

def test_04_match_ids_are_unique(connection):
    duplicates = connection.execute(text("""
        SELECT COUNT(*) FROM (
            SELECT match_id
            FROM fact_match
            GROUP BY match_id
            HAVING COUNT(*) > 1
        ) x
    """)).scalar()
    assert duplicates == 0

def test_05_valid_league_codes(connection):
    invalid = connection.execute(text("""
        SELECT COUNT(*)
        FROM fact_match
        WHERE league_code IS NULL
           OR league_code NOT IN ('bl1', 'bl2')
    """)).scalar()
    assert invalid == 0

def test_06_team_names_present(connection):
    missing = connection.execute(text("""
        SELECT COUNT(*)
        FROM fact_match
        WHERE team1_name IS NULL
           OR team2_name IS NULL
    """)).scalar()
    assert missing == 0

def test_07_finished_matches_have_scores(connection):
    missing = connection.execute(text("""
        SELECT COUNT(*)
        FROM fact_match
        WHERE match_finished = TRUE
          AND (team1_score IS NULL OR team2_score IS NULL)
    """)).scalar()
    assert missing == 0

def test_08_no_negative_scores(connection):
    invalid = connection.execute(text("""
        SELECT COUNT(*)
        FROM fact_match
        WHERE team1_score < 0 OR team2_score < 0
    """)).scalar()
    assert invalid == 0

def test_09_fact_goal_table_has_records(connection):
    count = connection.execute(text(
        "SELECT COUNT(*) FROM fact_goal"
    )).scalar()
    assert count > 0

def test_10_elo_ratings_exist(connection):
    count = connection.execute(text(
        "SELECT COUNT(*) FROM elo_rating"
    )).scalar()
    assert count > 0

def test_11_monte_carlo_results_exist(connection):
    count = connection.execute(text(
        "SELECT COUNT(*) FROM sim_results"
    )).scalar()
    assert count > 0

def test_12_all_data_quality_checks_pass(connection):
    failed = connection.execute(text("""
        SELECT COUNT(*)
        FROM dq_results
        WHERE status <> 'PASS'
    """)).scalar()
    assert failed == 0