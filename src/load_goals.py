import json
from pathlib import Path
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os

load_dotenv()

engine = create_engine(
    f"postgresql+psycopg2://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@"
    f"{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
)

data_folder = Path("data/raw")

total_processed = 0
total_inserted = 0

with engine.begin() as connection:

    for file_path in sorted(data_folder.glob("*.json")):

        print("Loading:", file_path.name)

        with open(file_path, "r", encoding="utf-8") as file:
            matches = json.load(file)

        for match in matches:
            match_id = match["matchID"]

            for goal in match.get("goals") or []:

                result = connection.execute(
                    text("""
                        INSERT INTO fact_goal (
                            goal_id, match_id, score_team1,
                            score_team2, match_minute,
                            goal_getter_id, goal_getter_name,
                            scoring_team_id, is_penalty,
                            is_own_goal, is_overtime, comment
                        )
                        VALUES (
                            :goal_id, :match_id, :score_team1,
                            :score_team2, :match_minute,
                            :goal_getter_id, :goal_getter_name,
                            :scoring_team_id, :is_penalty,
                            :is_own_goal, :is_overtime, :comment
                        )
                        ON CONFLICT (goal_id) DO NOTHING
                    """),
                    {
                        "goal_id": goal["goalID"],
                        "match_id": match_id,
                        "score_team1": goal.get("scoreTeam1"),
                        "score_team2": goal.get("scoreTeam2"),
                        "match_minute": goal.get("matchMinute"),
                        "goal_getter_id": goal.get("goalGetterID"),
                        "goal_getter_name": goal.get("goalGetterName"),
                        "scoring_team_id": goal.get("goalGetterScoreTeam"),
                        "is_penalty": goal.get("isPenalty"),
                        "is_own_goal": goal.get("isOwnGoal"),
                        "is_overtime": goal.get("isOvertime"),
                        "comment": goal.get("comment")
                    }
                )

                total_processed += 1
                total_inserted += result.rowcount

print("\nLoading completed!")
print("Goals processed:", total_processed)
print("New goals inserted:", total_inserted)