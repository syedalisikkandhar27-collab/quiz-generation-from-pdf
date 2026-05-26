import json

USERS_FILE = 'users.json'

def assign_ids_to_existing_users():
    try:
        with open(USERS_FILE, 'r') as f:
            users = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        users = []

    updated = False
    next_id = 1

    for user in users:
        if 'id' not in user:
            user['id'] = next_id
            next_id += 1
            updated = True
        else:
            next_id = max(next_id, user['id'] + 1)

    if updated:
        with open(USERS_FILE, 'w') as f:
            json.dump(users, f, indent=2)
        print("✅ IDs added to existing users.")
    else:
        print("✅ All users already have IDs.")

assign_ids_to_existing_users()
