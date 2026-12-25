
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os

load_dotenv()

DB_URL = (
    f"postgresql+psycopg2://{os.getenv('DB_USER')}:"
    f"{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:"
    f"{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
)

engine = create_engine(DB_URL)

checks = [
    ("Duplicate match IDs",
     "SELECT COUNT(*) FROM (SELECT match_id FROM fact_match GROUP BY match_id HAVING COUNT(*) > 1) x"),

    ("Missing match IDs",
     "SELECT COUNT(*) FROM fact_match WHERE match_id IS NULL"),

    ("Missing match dates",
     "SELECT COUNT(*) FROM fact_match WHERE match_date IS NULL"),

    ("Missing league codes",
     "SELECT COUNT(*) FROM fact_match WHERE league_code IS NULL"),

    ("Invalid league codes",
     "SELECT COUNT(*) FROM fact_match WHERE league_code NOT IN ('bl1', 'bl2')"),

    ("Missing home team details",
     "SELECT COUNT(*) FROM fact_match WHERE team1_id IS NULL OR team1_name IS NULL"),

    ("Missing away team details",
     "SELECT COUNT(*) FROM fact_match WHERE team2_id IS NULL OR team2_name IS NULL"),

    ("Same team playing itself",
     "SELECT COUNT(*) FROM fact_match WHERE team1_id = team2_id"),

    ("Negative match scores",
     "SELECT COUNT(*) FROM fact_match WHERE team1_score < 0 OR team2_score < 0"),

    ("Finished matches without scores",
     "SELECT COUNT(*) FROM fact_match WHERE match_finished = TRUE AND (team1_score IS NULL OR team2_score IS NULL)"),

    ("Goals without matching matches",
     "SELECT COUNT(*) FROM fact_goal g LEFT JOIN fact_match m ON g.match_id = m.match_id WHERE m.match_id IS NULL"),

    ("Negative goal minutes",
     "SELECT COUNT(*) FROM fact_goal WHERE match_minute < 0")
]

with engine.begin() as connection:

    connection.execute(text("""
        CREATE TABLE IF NOT EXISTS dq_results (
            check_id SERIAL PRIMARY KEY,
            check_name TEXT,
            status TEXT,
            failed_rows INT,
            checked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """))

    connection.execute(text("DELETE FROM dq_results"))

    print("\n===== DATA QUALITY REPORT =====\n")

    for name, query in checks:
        failed = connection.execute(text(query)).scalar_one()
        status = "PASS" if failed == 0 else "FAIL"

        connection.execute(
            text("""
                INSERT INTO dq_results
                (check_name, status, failed_rows)
                VALUES (:name, :status, :failed)
            """),
            {"name": name, "status": status, "failed": failed}
        )

        print(f"{name}: {status} | Failed rows: {failed}")

print("\nData quality checks completed!")
print("Total checks:", len(checks))
