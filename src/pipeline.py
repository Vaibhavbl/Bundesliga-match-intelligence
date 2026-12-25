import argparse
import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime

from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os

PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")

DB_URL = (
    f"postgresql+psycopg2://{os.getenv('DB_USER')}:"
    f"{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:"
    f"{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
)

engine = create_engine(DB_URL)

SRC = PROJECT_ROOT / "src"
LOG_DIR = PROJECT_ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)

LOG_FILE = LOG_DIR / "pipeline.log"

STEPS = [
    "download_all.py",
    "extract.py",
    "load_matches.py",
    "load_goals.py",
    "load_venues.py",
    "dq_checks.py"
]


def log(message):
    line = f"[{datetime.now()}] {message}"
    print(line)

    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def create_table():
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS etl_run_log (
                run_id SERIAL PRIMARY KEY,
                mode TEXT,
                started_at TIMESTAMP,
                ended_at TIMESTAMP,
                status TEXT,
                rows_processed INTEGER,
                error_message TEXT
            )
        """))


def run_step(script):
    path = SRC / script

    for attempt in range(1, 4):
        log("Running " + script)

        result = subprocess.run(
            [sys.executable, str(path)],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True
        )

        if result.stdout:
            log(result.stdout)

        if result.returncode == 0:
            log("SUCCESS: " + script)
            return

        log(result.stderr)
        time.sleep(2)

    raise Exception(script + " failed")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mode",
        choices=["full", "incremental"],
        default="full"
    )

    args = parser.parse_args()

    create_table()

    with engine.begin() as conn:
        run_id = conn.execute(text("""
            INSERT INTO etl_run_log
            (mode, started_at, status, rows_processed)
            VALUES (:mode, CURRENT_TIMESTAMP, 'RUNNING', 0)
            RETURNING run_id
        """), {"mode": args.mode}).scalar()

    try:
        steps = STEPS if args.mode == "full" else STEPS[1:]

        for step in steps:
            run_step(step)

        with engine.connect() as conn:
            rows = conn.execute(text("""
                SELECT
                    (SELECT COUNT(*) FROM fact_match) +
                    (SELECT COUNT(*) FROM fact_goal)
            """)).scalar()

        with engine.begin() as conn:
            conn.execute(text("""
                UPDATE etl_run_log
                SET ended_at = CURRENT_TIMESTAMP,
                    status = 'SUCCESS',
                    rows_processed = :rows
                WHERE run_id = :id
            """), {"rows": rows, "id": run_id})

        log("PIPELINE COMPLETED SUCCESSFULLY")

    except Exception as error:
        with engine.begin() as conn:
            conn.execute(text("""
                UPDATE etl_run_log
                SET ended_at = CURRENT_TIMESTAMP,
                    status = 'FAILED',
                    error_message = :error
                WHERE run_id = :id
            """), {"error": str(error), "id": run_id})

        log("PIPELINE FAILED: " + str(error))
        sys.exit(1)


if __name__ == "__main__":
    main()