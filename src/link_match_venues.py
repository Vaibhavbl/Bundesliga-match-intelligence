
import json
from pathlib import Path
import psycopg2
from dotenv import load_dotenv
import os

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

conn = psycopg2.connect(
    host=os.getenv("DB_HOST"),
    port=os.getenv("DB_PORT"),
    dbname=os.getenv("DB_NAME"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD")
)

raw_folder = ROOT / "data" / "raw"
venue_links = {}

for file in raw_folder.glob("*.json"):
    with open(file, "r", encoding="utf-8") as f:
        matches = json.load(f)

    if isinstance(matches, dict):
        matches = matches.get("data", matches.get("matches", []))

    for match in matches:
        match_id = match.get("matchID")
        location = match.get("location") or {}

        venue_id = location.get("locationID")

        if match_id and venue_id:
            venue_links[match_id] = venue_id

cursor = conn.cursor()

cursor.executemany(
    """
    UPDATE fact_match
    SET venue_id = %s
    WHERE match_id = %s
    """,
    [(venue, match) for match, venue in venue_links.items()]
)

conn.commit()

cursor.execute("""
    SELECT COUNT(*)
    FROM fact_match
    WHERE venue_id IS NOT NULL
""")

linked = cursor.fetchone()[0]

cursor.execute("""
    SELECT COUNT(*)
    FROM fact_match
""")

total = cursor.fetchone()[0]

print("Venue linking completed!")
print("Unique match-venue links found:", len(venue_links))
print("Matches linked:", linked)
print("Total matches:", total)

cursor.close()
conn.close()
