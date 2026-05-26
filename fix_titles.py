import json

# Load quizzes
with open("quizzes.json", "r") as f:
    quizzes = json.load(f)

# Build lookup: {quiz_id: title}
quiz_title_map = {q["quiz_id"]: q["title"] for q in quizzes}

# Load results
try:
    with open("results.json", "r") as f:
        results = json.load(f)
except (FileNotFoundError, json.JSONDecodeError):
    print("❌ Could not read results.json")
    results = []

updated = 0

# Fix titles
for r in results:
    if "quiz_title" not in r and r.get("quiz_id") in quiz_title_map:
        r["quiz_title"] = quiz_title_map[r["quiz_id"]]
        updated += 1

# Save updated results
with open("results.json", "w") as f:
    json.dump(results, f, indent=2)

print(f"✅ Updated {updated} old result(s) with missing quiz_title.")
