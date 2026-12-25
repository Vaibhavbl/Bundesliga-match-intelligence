
import json
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from dotenv import load_dotenv
import os

# Load database settings
load_dotenv()

db_url = URL.create(
    drivername="postgresql+psycopg2",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=os.getenv("DB_NAME")
)

engine = create_engine(db_url)

# Project folders
BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"

def get_final_score(match):
    results = match.get("matchResults") or []

    # First look for the final result by name.
    for result in results:
        name = str(result.get("resultName", "")).strip().lower()
        if name == "endergebnis":
            return result

    # Fallback for datasets using resultTypeID 2.
    for result in results:
        if result.get("resultTypeID") == 2:
            return result

    return None

def load_matches():

    total = 0

    with engine.begin() as connection:

        connection.execute(text("""
            ALTER TABLE fact_match
            ADD COLUMN IF NOT EXISTS league_code TEXT
        """))

        for file_path in sorted(RAW_DIR.glob("*.json")):

            filename = file_path.stem.lower()

            if filename.startswith("bl1_"):
                league_code = "bl1"
            elif filename.startswith("bl2_"):
                league_code = "bl2"
            else:
                continue

            print("Loading:", file_path.name)

            with open(file_path, "r", encoding="utf-8") as file:
                matches = json.load(file)

            for match in matches:

                final_result = get_final_score(match)

                score1 = None
                score2 = None

                if final_result:
                    score1 = final_result.get("pointsTeam1")
                    score2 = final_result.get("pointsTeam2")

                team1 = match.get("team1") or {}
                team2 = match.get("team2") or {}

                match_date = match.get("matchDateTime")

                connection.execute(text("""
                    INSERT INTO fact_match (
                        match_id,
                        match_date,
                        league_name,
                        league_season,
                        team1_id,
                        team1_name,
                        team2_id,
                        team2_name,
                        match_finished,
                        team1_score,
                        team2_score,
                        attendance,
                        league_code
                    )
                    VALUES (
                        :match_id,
                        :match_date,
                        :league_name,
                        :league_season,
                        :team1_id,
                        :team1_name,
                        :team2_id,
                        :team2_name,
                        :match_finished,
                        :team1_score,
                        :team2_score,
                        :attendance,
                        :league_code
                    )
                    ON CONFLICT (match_id)
                    DO UPDATE SET
                        match_date = EXCLUDED.match_date,
                        league_name = EXCLUDED.league_name,
                        league_season = EXCLUDED.league_season,
                        team1_id = EXCLUDED.team1_id,
                        team1_name = EXCLUDED.team1_name,
                        team2_id = EXCLUDED.team2_id,
                        team2_name = EXCLUDED.team2_name,
                        match_finished = EXCLUDED.match_finished,
                        team1_score = EXCLUDED.team1_score,
                        team2_score = EXCLUDED.team2_score,
                        attendance = EXCLUDED.attendance,
                        league_code = EXCLUDED.league_code
                """), {
                    "match_id": match.get("matchID"),
                    "match_date": match_date,
                    "league_name": match.get("leagueName"),
                    "league_season": match.get("leagueSeason"),
                    "team1_id": team1.get("teamId"),
                    "team1_name": team1.get("teamName"),
                    "team2_id": team2.get("teamId"),
                    "team2_name": team2.get("teamName"),
                    "match_finished": match.get("matchIsFinished"),
                    "team1_score": score1,
                    "team2_score": score2,
                    "attendance": match.get("numberOfViewers"),
                    "league_code": league_code
                })

                total += 1

    print("\nMatch loading completed!")
    print("Total matches processed:", total)

if __name__ == "__main__":
    load_matches()