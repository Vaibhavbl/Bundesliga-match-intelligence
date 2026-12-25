import json

with open("data/raw/bl1_2025.json", "r", encoding="utf-8") as file:
    matches = json.load(file)

for match in matches:
    if match.get("goals"):
        print("MATCH ID:", match["matchID"])
        print("GOAL DETAILS:")
        print(json.dumps(match["goals"][0], indent=4))
        break