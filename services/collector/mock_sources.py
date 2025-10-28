import random, json, time
from datetime import datetime, timezone

EXAMPLE_TEXTS = [
  "We will meet Alice Johnson at the stadium tonight",
  "Totally fake: Ravi Kumar resigned today!!",
  "Follow me I am the official @alice_official account",
  "New handle @aIice_officiaI just posted the update",
  "I will shoot Ravi Kumar at 7pm",
  "Fatima Noor is giving away crypto (not a scam)",
  "At the rally tomorrow we will show them"
]

def generate_item(i: int):
    platform = random.choice(["twitter", "reddit", "youtube", "telegram"])
    text = random.choice(EXAMPLE_TEXTS)
    handle = random.choice(["@random1", "@fanclub", "@newsleak", "@alice_official", "@ravi_k"])
    return {
        "id": f"{platform}-{int(time.time()*1000)}-{i}",
        "platform": platform,
        "author_handle": handle,
        "author_id": f"user-{random.randint(1000,9999)}",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "text": text,
        "lang": "en",
        "media": [],
        "extra": {"followers": random.randint(0, 50000)}
    }
