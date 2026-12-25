from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from collections import defaultdict
import os
import math

load_dotenv()

DB_URL = (
    f"postgresql+psycopg2://{os.getenv('DB_USER')}:"
    f"{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:"
    f"{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
)

engine = create_engine(DB_URL)

# Elo configuration
INITIAL_RATING = 1500
K_FACTOR = 20
HOME_ADVANTAGE = 60


def expected_score(rating_a, rating_b):
    return 1 / (1 + 10 ** ((rating_b - rating_a) / 400))


def goal_difference_multiplier(goal_difference, rating_difference):
    difference = abs(goal_difference)

    if difference == 0:
        return 1

    return (
        math.log(difference + 1)
        * (2.2 / (abs(rating_difference) * 0.001 + 2.2))
    )


ratings = defaultdict(lambda: INITIAL_RATING)
team_names = {}
history = []

print("Loading completed matches...")

with engine.connect() as connection:
    matches = connection.execute(text("""
        SELECT
            match_id,
            match_date,
            team1_id,
            team1_name,
            team2_id,
            team2_name,
            team1_score,
            team2_score
        FROM fact_match
        WHERE match_finished = TRUE
          AND team1_score IS NOT NULL
          AND team2_score IS NOT NULL
        ORDER BY match_date, match_id
    """)).fetchall()

print("Matches found:", len(matches))

for match in matches:

    (
        match_id,
        match_date,
        team1_id,
        team1_name,
        team2_id,
        team2_name,
        score1,
        score2
    ) = match

    team_names[team1_id] = team1_name
    team_names[team2_id] = team2_name

    # Ratings immediately BEFORE this match
    rating1 = ratings[team1_id]
    rating2 = ratings[team2_id]

    # Home advantage applied to expected probability
    expected1 = expected_score(
        rating1 + HOME_ADVANTAGE,
        rating2
    )

    expected2 = 1 - expected1

    # Actual match result
    if score1 > score2:
        actual1, actual2 = 1, 0
    elif score1 < score2:
        actual1, actual2 = 0, 1
    else:
        actual1, actual2 = 0.5, 0.5

    # Goal difference adjustment
    goal_diff = abs(score1 - score2)

    multiplier = goal_difference_multiplier(
        goal_diff,
        rating1 - rating2
    )

    # Calculate ratings AFTER this match
    new_rating1 = rating1 + K_FACTOR * multiplier * (
        actual1 - expected1
    )

    new_rating2 = rating2 + K_FACTOR * multiplier * (
        actual2 - expected2
    )

    # Store both teams' rating history
    history.append({
        "team_id": team1_id,
        "match_id": match_id,
        "rating_before": rating1,
        "rating_after": new_rating1,
        "k_factor": K_FACTOR
    })

    history.append({
        "team_id": team2_id,
        "match_id": match_id,
        "rating_before": rating2,
        "rating_after": new_rating2,
        "k_factor": K_FACTOR
    })

    # Update ratings for the NEXT match
    ratings[team1_id] = new_rating1
    ratings[team2_id] = new_rating2


print("\nElo calculation completed!")
print("Total teams:", len(ratings))
print("Rating history records:", len(history))


# Save complete history and latest ratings
print("\nSaving ratings to PostgreSQL...")

with engine.begin() as connection:

    # Rebuild history from scratch
    connection.execute(text("DELETE FROM elo_rating_history"))

    connection.execute(
        text("""
            INSERT INTO elo_rating_history
                (team_id, match_id, rating_before,
                 rating_after, k_factor)
            VALUES
                (:team_id, :match_id, :rating_before,
                 :rating_after, :k_factor)
        """),
        history
    )

    for team_id, rating in ratings.items():

        connection.execute(text("""
            INSERT INTO elo_rating
                (team_id, team_name, elo_rating)
            VALUES
                (:team_id, :team_name, :rating)
            ON CONFLICT (team_id)
            DO UPDATE SET
                team_name = EXCLUDED.team_name,
                elo_rating = EXCLUDED.elo_rating,
                calculated_at = CURRENT_TIMESTAMP
        """), {
            "team_id": team_id,
            "team_name": team_names[team_id],
            "rating": round(rating, 2)
        })


print("\nElo history and latest ratings saved successfully!")

print("\nTOP 10 TEAMS BY ELO")

for team_id, rating in sorted(
    ratings.items(),
    key=lambda item: item[1],
    reverse=True
)[:10]:

    print(
        team_names[team_id],
        round(rating, 2)
    )