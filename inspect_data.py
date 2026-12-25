import json

with open("data/raw/bl1_2025.json", "r", encoding="utf-8") as file:
    matches = json.load(file)

match = matches[0]

print("AVAILABLE MATCH FIELDS:")
for key, value in match.items():
    print(key, ":", type(value).__name__)

print("\nTEAM DETAILS:")
print(match.get("team1"))
print(match.get("team2"))

print("\nRESULT DETAILS:")
print(match.get("matchResults"))