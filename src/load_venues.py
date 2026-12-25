
import json
from pathlib import Path
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os

load_dotenv()

engine = create_engine(
    f"postgresql+psycopg2://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}"
    f"@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
)

venues = {}

for file in Path("data/raw").glob("*.json"):
    with open(file, encoding="utf-8") as f:
        matches = json.load(f)

    for match in matches:
        location = match.get("location")

        if isinstance(location, dict):
            venue_id = location.get("locationID")
            stadium = location.get("locationStadium")
            city = location.get("locationCity")

            if venue_id and stadium:
                venues[venue_id] = (
                    f"{stadium} - {city}" if city else stadium
                )

with engine.begin() as conn:
    for venue_id, venue_name in venues.items():
        conn.execute(
            text("""
                INSERT INTO dim_venue (venue_id, venue_name)
                VALUES (:id, :name)
                ON CONFLICT DO NOTHING
            """),
            {"id": venue_id, "name": venue_name}
        )

print(f"Successfully loaded {len(venues)} unique venues.")
