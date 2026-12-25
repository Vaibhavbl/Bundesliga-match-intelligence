
import os
import json
import requests
import psycopg2
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": os.getenv("DB_PORT"),
    "dbname": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
}

RAW_DIR = Path("data/raw")
LEAGUES = ["bl1", "bl2"]
SEASONS = range(2010, 2026)

API_URL = "https://api.openligadb.de/getbltable/{}/{}"

def load_raw_match_ids(league, season):
    path = RAW_DIR / f"{league}_{season}.json"

    if not path.exists():
        raise FileNotFoundError(f"Missing raw file: {path}")

    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, dict):
        for key in ("data", "matches", "result"):
            if isinstance(data.get(key), list):
                data = data[key]
                break

    if not isinstance(data, list):
        raise ValueError(f"Unexpected JSON structure: {path}")

    ids = {
        int(row["matchID"])
        for row in data
        if row.get("matchID") is not None
    }

    if not ids:
        raise ValueError(f"No match IDs found in {path}")

    return ids

def get_official_table(league, season):
    url = API_URL.format(league, season)
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    return response.json()

def main():
    connection = psycopg2.connect(**DB_CONFIG)
    cursor = connection.cursor()

    try:
        validation_rows = []

        for league in LEAGUES:
            for season in SEASONS:
                print(f"Processing {league.upper()} {season}/{season + 1}")

                match_ids = load_raw_match_ids(league, season)
                official_rows = get_official_table(league, season)

                if not isinstance(official_rows, list):
                    raise ValueError("Unexpected official table response")

                cursor.execute("""
                    SELECT match_id, team1_id, team2_id,
                           team1_score, team2_score
                    FROM fact_match
                    WHERE match_id = ANY(%s)
                      AND match_finished = TRUE
                      AND team1_score IS NOT NULL
                      AND team2_score IS NOT NULL
                """, (list(match_ids),))

                matches = cursor.fetchall()

                if not matches:
                    raise ValueError(
                        f"No finished database matches for {league} {season}"
                    )

                # Calculate points using team IDs.
                points = {}

                for match_id, team1, team2, score1, score2 in matches:
                    team1 = int(team1)
                    team2 = int(team2)

                    points.setdefault(team1, 0)
                    points.setdefault(team2, 0)

                    if score1 > score2:
                        points[team1] += 3
                    elif score2 > score1:
                        points[team2] += 3
                    else:
                        points[team1] += 1
                        points[team2] += 1

                for official in official_rows:
                    team_id = official.get("teamInfoId")
                    team_name = official.get("teamName")
                    official_points = official.get("points")

                    if team_id is None or official_points is None:
                        raise ValueError(
                            f"Missing team ID or points: {official}"
                        )

                    team_id = int(team_id)
                    calculated = points.get(team_id)

                    if calculated is None:
                        reason = "TEAM_ID_NOT_FOUND"
                        difference = None
                    else:
                        difference = calculated - int(official_points)
                        reason = (
                            "MATCH" if difference == 0
                            else "POINTS_MISMATCH"
                        )

                    validation_rows.append((
                        league.upper(),
                        season,
                        team_name,
                        calculated,
                        int(official_points),
                        difference,
                        reason
                    ))

        # Replace old validation data only after all seasons are processed.
        cursor.execute("DELETE FROM table_validation")

        cursor.executemany("""
            INSERT INTO table_validation (
                league_code,
                league_season,
                team_name,
                calculated_points,
                official_points,
                points_diff,
                validation_reason,
                checked_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
        """, validation_rows)

        connection.commit()

        total = len(validation_rows)
        matched = sum(1 for row in validation_rows if row[6] == "MATCH")
        mismatched = total - matched

        print("\nVALIDATION COMPLETED")
        print("Total teams:", total)
        print("Matching teams:", matched)
        print("Mismatched teams:", mismatched)

    except Exception as error:
        connection.rollback()
        print("ERROR:", error)
        raise

    finally:
        cursor.close()
        connection.close()

if __name__ == "__main__":
    main()