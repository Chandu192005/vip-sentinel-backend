import os, json, asyncio
import redis.asyncio as redis
from mock_sources import generate_item

STREAM = "raw_posts"

async def main():
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    interval = float(os.environ.get("COLLECT_INTERVAL_SEC", "5"))
    r = redis.from_url(redis_url)
    i = 0
    print(f"[collector] publishing to {STREAM} every {interval}s")
    while True:
        item = generate_item(i)
        await r.xadd(STREAM, {"payload": json.dumps(item)})
        i += 1
        await asyncio.sleep(interval)

if __name__ == "__main__":
    asyncio.run(main())
