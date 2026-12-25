
import requests
import json
import time
from pathlib import Path

BASE_URL = "https://api.openligadb.de"
OUTPUT_DIR = Path("data/raw")

def download_season(league, season):
    filename = OUTPUT_DIR / f"{league}_{season}.json"

    # Avoid downloading data that already exists
    if filename.exists():
        print(f"Already downloaded: {filename}")
        return

    url = f"{BASE_URL}/getmatchdata/{league}/{season}"

    try:
        print(f"Downloading {league} - {season}...")

        response = requests.get(url, timeout=60)
        response.raise_for_status()

        data = response.json()

        if not isinstance(data, list):
            raise ValueError("Unexpected API response format")

        with open(filename, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4, ensure_ascii=False)

        print(f"Saved {len(data)} matches.")

    except Exception as error:
        print(f"FAILED: {league} {season}: {error}")

    time.sleep(1)

if __name__ == "__main__":
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for league in ["bl1", "bl2"]:
        for season in range(2010, 2026):
            download_season(league, season)

    print("\nDownload process completed!")