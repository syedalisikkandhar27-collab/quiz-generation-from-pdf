import json

INPUT_FILE = "questions.json"
OUTPUT_FILE = "questions_cleaned.json"

def normalize_question(q):
    # Fix common typos in keys
    if "quesstion" in q:
        q["question"] = q.pop("quesstion")
    if "point" in q:
        q["question"] = q.pop("point")
    return q

def question_signature(q):
    """Create a unique identifier for deduplication."""
    return (q.get("quiz_id"), q.get("question", "").strip().lower())

def is_valid_question(q):
    return (
        isinstance(q.get("question"), str) and
        isinstance(q.get("options"), list) and len(q["options"]) == 4 and
        isinstance(q.get("answer"), str) and
        isinstance(q.get("explanation"), str)
    )

def clean_questions():
    try:
        with open(INPUT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"❌ Failed to load {INPUT_FILE}: {e}")
        return

    seen = set()
    cleaned = []

    for q in data:
        q = normalize_question(q)
        sig = question_signature(q)

        if sig in seen:
            print(f"⚠️ Duplicate skipped: {q.get('question')}")
            continue

        if is_valid_question(q):
            seen.add(sig)
            cleaned.append(q)
        else:
            print(f"⚠️ Invalid question skipped: {q}")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(cleaned, f, indent=2)

    print(f"✅ Cleaned {len(cleaned)} questions. Saved to {OUTPUT_FILE}")

if __name__ == "__main__":
    clean_questions()
