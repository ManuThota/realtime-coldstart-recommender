"""
Simulate a stream of click events to populate Redis with trending data
and exercise the real-time profile update pipeline.

Usage:
  python scripts/simulate_events.py
  python scripts/simulate_events.py --users 20 --events 200 --delay 0.05
"""

import sys
import os
import time
import random
import argparse
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

API_BASE = "http://localhost:8000"


def parse_args():
    parser = argparse.ArgumentParser(description="Simulate click events")
    parser.add_argument("--users",  type=int, default=15,  help="Number of simulated users")
    parser.add_argument("--items",  type=int, default=50,  help="Number of items in the catalogue")
    parser.add_argument("--events", type=int, default=100, help="Total click events to send")
    parser.add_argument("--delay",  type=float, default=0.1, help="Seconds between events")
    return parser.parse_args()


def check_api_ready():
    try:
        resp = requests.get(f"{API_BASE}/health", timeout=3)
        return resp.status_code == 200
    except Exception:
        return False


def main():
    args = parse_args()

    print(f"Checking API at {API_BASE}...")
    if not check_api_ready():
        print("❌  API is not reachable. Start the server first:")
        print("    uvicorn app.main:app --reload")
        sys.exit(1)

    print(f"✅  API ready. Simulating {args.events} click events...")
    print(f"    Users: 1–{args.users} | Items: 1–{args.items}\n")

    success = 0
    failure = 0

    # Give users a slight genre preference bias
    user_preferred_items = {
        uid: random.sample(range(1, args.items + 1), k=min(10, args.items))
        for uid in range(1, args.users + 1)
    }

    for i in range(1, args.events + 1):
        user_id = random.randint(1, args.users)
        # 70% chance to pick from preferred items, 30% random exploration
        if random.random() < 0.7:
            item_id = random.choice(user_preferred_items[user_id])
        else:
            item_id = random.randint(1, args.items)

        try:
            resp = requests.post(
                f"{API_BASE}/events/click",
                json={"user_id": user_id, "item_id": item_id},
                timeout=3,
            )
            if resp.status_code == 200:
                success += 1
                status = "✅"
            else:
                failure += 1
                status = f"❌ ({resp.status_code})"
        except requests.RequestException as e:
            failure += 1
            status = f"❌ ({e})"

        print(f"  [{i:4d}/{args.events}] user={user_id:3d} item={item_id:3d} {status}")
        time.sleep(args.delay)

    print(f"\nSimulation complete. Success: {success} | Failed: {failure}")
    print(f"\nFetch recommendations for any user:")
    print(f"  curl {API_BASE}/recommend/1")
    print(f"  curl {API_BASE}/trending")


if __name__ == "__main__":
    main()
