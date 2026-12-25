
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"

load_dotenv(ROOT / ".env")

database_url = os.getenv("DATABASE_URL")

if database_url:
    engine = create_engine(database_url)
else:
    host = os.getenv("DB_HOST") or os.getenv("PGHOST") or "localhost"
    port = os.getenv("DB_PORT") or os.getenv("PGPORT") or "5432"
    name = os.getenv("DB_NAME") or os.getenv("PGDATABASE")
    user = os.getenv("DB_USER") or os.getenv("PGUSER")
    password = os.getenv("DB_PASSWORD") or os.getenv("PGPASSWORD")

    if not all([name, user, password]):
        raise RuntimeError(
            "Database settings not found. Check your existing .env configuration."
        )

    url = URL.create(
        "postgresql+psycopg2",
        username=user,
        password=password,
        host=host,
        port=int(port),
        database=name
    )
    engine = create_engine(url)

updates = {}

def collect_matches(obj):
    if isinstance(obj, list):
        for item in obj:
            collect_matches(item)

    elif isinstance(obj, dict):
        match_id = obj.get("matchID")
        group = obj.get("group")

        if match_id is not None and isinstance(group, dict):
            group_id = group.get("groupID")
            group_name = group.get("groupName")

            if group_id is not None:
                updates[int(match_id)] = {
                    "matchday_id": int(group_id),
                    "matchday_name": group_name
                }

        for value in obj.values():
            if isinstance(value, (dict, list)):
                collect_matches(value)

files = list(RAW.glob("*.json"))

print("JSON files found:", len(files))

for file in files:
    try:
        with file.open("r", encoding="utf-8") as f:
            data = json.load(f)

        collect_matches(data)
        print("Read:", file.name)

    except Exception as error:
        print("Error reading", file.name, ":", error)

print("Unique matches with matchday data:", len(updates))

if not updates:
    raise RuntimeError("No matchday records found. Database was not updated.")

sql = text("""
    UPDATE fact_match
    SET matchday_id = :matchday_id,
        matchday_name = :matchday_name
    WHERE match_id = :match_id
""")

with engine.begin() as connection:
    for match_id, values in updates.items():
        connection.execute(
            sql,
            {
                "match_id": match_id,
                **values
            }
        )

    updated = connection.execute(text("""
        SELECT COUNT(*)
        FROM fact_match
        WHERE matchday_id IS NOT NULL
    """)).scalar()

print("Matchday loading completed.")
print("Database matches with matchday:", updated)