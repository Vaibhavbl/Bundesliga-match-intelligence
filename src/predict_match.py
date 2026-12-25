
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

# Read Elo ratings from PostgreSQL
with engine.connect() as connection:
    teams = connection.execute(text("""
        SELECT team_id, team_name, elo_rating
        FROM elo_rating
    """)).fetchall()

ratings = {}

for team in teams:
    ratings[team.team_id] = {
        "name": team.team_name,
        "rating": float(team.elo_rating)
    }

print("Teams loaded:", len(ratings))
print("Elo ratings loaded successfully!")
for team in teams:
    print(team.team_name)

def predict_match(home_rating, away_rating, home_advantage=60):
    adjusted_home = home_rating + home_advantage

    home_strength = 1 / (
        1 + 10 ** ((away_rating - adjusted_home) / 400)
    )

    away_strength = 1 - home_strength

    # Simple draw estimate for our first model
    draw_probability = 0.26

    home_probability = home_strength * (1 - draw_probability)
    away_probability = away_strength * (1 - draw_probability)

    return (
        home_probability * 100,
        draw_probability * 100,
        away_probability * 100
    )


home = input("Enter home team name: ").strip()
away = input("Enter away team name: ").strip()

home_team = next(
    (v for v in ratings.values() if v["name"].lower() == home.lower()),
    None
)

away_team = next(
    (v for v in ratings.values() if v["name"].lower() == away.lower()),
    None
)

if home_team and away_team:
    h, d, a = predict_match(
        home_team["rating"],
        away_team["rating"]
    )

    print("\nMatch Prediction")
    print(home_team["name"], "Win:", round(h, 2), "%")
    print("Draw:", round(d, 2), "%")
    print(away_team["name"], "Win:", round(a, 2), "%")
else:
    print("Team not found. Check the team name.")
