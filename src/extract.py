
import requests
import json
import time
from pathlib import Path

BASE_URL = "https://api.openligadb.de"

def fetch_season(league, season):
    url = f"{BASE_URL}/getmatchdata/{league}/{season}"

    print(f"Fetching {league} season {season}...")

    response = requests.get(url, timeout=30)
    response.raise_for_status()

    matches = response.json()

    output_dir = Path("data/raw")
    output_dir.mkdir(parents=True, exist_ok=True)

    filename = output_dir / f"{league}_{season}.json"

    with open(filename, "w", encoding="utf-8") as file:
        json.dump(matches, file, indent=4, ensure_ascii=False)

    print(f"Saved {len(matches)} matches to {filename}")

    return matches

if __name__ == "__main__":
    matches = fetch_season("bl1", 2025)
    print("Total matches:", len(matches))

    time.sleep(1)