import json
from pathlib import Path

file_path = Path("data/raw/bl2_2010.json")

with open(file_path, encoding="utf-8") as file:
    matches = json.load(file)

for match in matches:
    if match.get("matchID") == 10391:
        print(json.dumps(match.get("matchResults"), indent=4))
        break