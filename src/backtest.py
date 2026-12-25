
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os

# 1. Database connection
load_dotenv()

DB_URL = (
    f"postgresql+psycopg2://{os.getenv('DB_USER')}:"
    f"{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:"
    f"{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
)

engine = create_engine(DB_URL)

# 2. Load training and testing matches
with engine.connect() as connection:

    training_matches = connection.execute(text("""
        SELECT team1_id, team2_id, team1_score, team2_score
        FROM fact_match
        WHERE match_finished = TRUE
          AND team1_score IS NOT NULL
          AND team2_score IS NOT NULL
          AND league_season BETWEEN 2010 AND 2018
        ORDER BY match_date, match_id
    """)).fetchall()

    testing_matches = connection.execute(text("""
        SELECT team1_id, team2_id, team1_score, team2_score
        FROM fact_match
        WHERE match_finished = TRUE
          AND team1_score IS NOT NULL
          AND team2_score IS NOT NULL
          AND league_season BETWEEN 2019 AND 2025
        ORDER BY match_date, match_id
    """)).fetchall()

print("Training matches:", len(training_matches))
print("Testing matches:", len(testing_matches))

# 3. Elo functions
def expected_score(rating_a, rating_b):
    return 1 / (1 + 10 ** ((rating_b - rating_a) / 400))

def update_rating(rating, expected, actual, k=20):
    return rating + k * (actual - expected)

def predict_probabilities(home_rating, away_rating):
    home_strength = expected_score(home_rating + 60, away_rating)
    draw = 0.26
    home = home_strength * (1 - draw)
    away = (1 - home_strength) * (1 - draw)
    return [home, draw, away]

def brier_score(predicted, actual):
    return sum((p - a) ** 2 for p, a in zip(predicted, actual))

# 4. Train Elo using 2010–2018
ratings = {}

for match in training_matches:

    home_id, away_id, home_score, away_score = match

    ratings.setdefault(home_id, 1500)
    ratings.setdefault(away_id, 1500)

    home_rating = ratings[home_id]
    away_rating = ratings[away_id]

    expected_home = expected_score(home_rating + 60, away_rating)
    expected_away = 1 - expected_home

    if home_score > away_score:
        actual_home, actual_away = 1, 0
    elif home_score < away_score:
        actual_home, actual_away = 0, 1
    else:
        actual_home, actual_away = 0.5, 0.5

    ratings[home_id] = update_rating(
        home_rating, expected_home, actual_home
    )

    ratings[away_id] = update_rating(
        away_rating, expected_away, actual_away
    )

print("\nElo training completed!")
print("Teams trained:", len(ratings))

# 5. Test predictions using 2019–2025
total_brier = 0
tested_matches = 0

for match in testing_matches:

    home_id, away_id, home_score, away_score = match

    # New teams start at 1500 if not present in training
    ratings.setdefault(home_id, 1500)
    ratings.setdefault(away_id, 1500)

    home_rating = ratings[home_id]
    away_rating = ratings[away_id]

    predicted = predict_probabilities(home_rating, away_rating)

    if home_score > away_score:
        actual = [1, 0, 0]
        actual_home, actual_away = 1, 0

    elif home_score < away_score:
        actual = [0, 0, 1]
        actual_home, actual_away = 0, 1

    else:
        actual = [0, 1, 0]
        actual_home, actual_away = 0.5, 0.5

    total_brier += brier_score(predicted, actual)
    tested_matches += 1

    # Update ratings only after making the prediction
    expected_home = expected_score(home_rating + 60, away_rating)
    expected_away = 1 - expected_home

    ratings[home_id] = update_rating(
        home_rating, expected_home, actual_home
    )

    ratings[away_id] = update_rating(
        away_rating, expected_away, actual_away
    )

# 6. Final results
print("\n========== BACKTEST RESULTS ==========")
print("Training matches:", len(training_matches))
print("Testing matches:", tested_matches)

if tested_matches > 0:
    print("Average Brier Score:",
          round(total_brier / tested_matches, 4))
else:
    print("No testing matches available.")
# 7. Baseline model evaluation

baseline = [0.4427, 0.2661, 0.2912]

baseline_total = 0

for match in testing_matches:

    home_id, away_id, home_score, away_score = match

    if home_score > away_score:
        actual = [1, 0, 0]
    elif home_score < away_score:
        actual = [0, 0, 1]
    else:
        actual = [0, 1, 0]

    baseline_total += brier_score(baseline, actual)

baseline_score = baseline_total / len(testing_matches)

print("\n========== MODEL COMPARISON ==========")
print("Elo Brier Score: 0.6177")
print("Baseline Brier Score:", round(baseline_score, 4))