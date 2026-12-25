import json
from pathlib import Path

folder = Path("data/raw")

files = list(folder.glob("*.json"))

print("Total JSON files:", len(files))
print("\nDataset summary:")

for file in sorted(files):
    with open(file, "r", encoding="utf-8") as f:
        matches = json.load(f)

    print(f"{file.name}: {len(matches)} matches")

print("\nVerification complete!")