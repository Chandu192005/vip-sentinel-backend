
import sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "common")))
import os, json, asyncio, re
from datetime import datetime
from langdetect import detect
import redis.asyncio as redis
from vip_common.schemas import RawPost, EnrichedPost
import pathlib

STREAM_IN = "raw_posts"
STREAM_OUT = "enriched_posts"

def load_config():
    cfg_path = os.environ.get("VIP_CONFIG", "/app/vips.json")
    with open(cfg_path, "r", encoding="utf-8") as f:
        return json.load(f)

CFG = load_config()
VIP_NAMES = [(v["name"], set([v["name"].lower(), *[a.lower() for a in v.get("aliases", [])]])) for v in CFG["vips"]]
OFFICIALS = {h.lower() for v in CFG["vips"] for h in v.get("official_handles", [])}
WEAPON_WORDS = set(CFG["keywords"]["weapon"])
TIME_PLACE = set(CFG["keywords"]["time_place"])

def find_vips(text: str):
    t = text.lower()
    hits = []
    for name, aliases in VIP_NAMES:
        if any(alias in t for alias in aliases):
            hits.append(name)
    return hits

def simple_sentiment(text: str):
    # crude heuristic: +1 for positive words, -1 for negative/threat words
    pos = ["good", "love", "support", "great"]
    neg = ["hate", "kill", "shoot", "bomb", "fake", "resign"]
    score = 0
    tl = text.lower()
    for w in pos:
        if w in tl: score += 1
    for w in neg:
        if w in tl: score -= 1
    return max(-1.0, min(1.0, score/3.0))

def simple_toxicity(text: str):
    bad = ["kill", "shoot", "bomb", "idiot", "stupid", "die"]
    tl = text.lower()
    return float(sum(1 for w in bad if w in tl)) / 3.0

def has_time_place(text: str):
    tl = text.lower()
    return any(k in tl for k in TIME_PLACE)

def weapon_terms(text: str):
    tl = text.lower()
    return [w for w in WEAPON_WORDS if w in tl]

def impersonation_hints(text: str, author: str):
    hints = {}
    tl = text.lower()
    # look for "official" claims or homoglyph-like change (very naive)
    hints["claims_official"] = "official" in tl or "i am the official" in tl
    hints["looks_like_official"] = author.lower() not in OFFICIALS and any(h in tl for h in list(OFFICIALS)[:2])
    return hints

async def process_one(r, msg_id, payload):
    raw = RawPost.model_validate_json(payload["payload"])
    try:
        lang = detect(raw.text) if not raw.lang else raw.lang
    except:
        lang = "en"
    vip_matches = find_vips(raw.text)
    enriched = EnrichedPost(
        id=raw.id,
        platform=raw.platform,
        created_at=raw.created_at,
        text=raw.text,
        lang=lang,
        vip_matches=vip_matches,
        sentiment=simple_sentiment(raw.text),
        toxicity=min(1.0, simple_toxicity(raw.text)),
        has_time_place_hint=has_time_place(raw.text),
        weapon_words=weapon_terms(raw.text),
        impersonation_hints=impersonation_hints(raw.text, raw.author_handle),
        source=raw
    )
    await r.xadd(STREAM_OUT, {"payload": enriched.model_dump_json()})

async def main():
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    r = redis.from_url(redis_url)
    group = "proc_group"
    consumer = "proc_1"
    try:
        await r.xgroup_create(STREAM_IN, group, id="$", mkstream=True)
    except Exception:
        pass
    print(f"[processor] consuming {STREAM_IN} → producing {STREAM_OUT}")
    while True:
        resp = await r.xreadgroup(group, consumer, streams={STREAM_IN: ">"}, count=10, block=5000)
        if not resp: continue
        for _, msgs in resp:
            for msg_id, payload in msgs:
                await process_one(r, msg_id, payload)
                await r.xack(STREAM_IN, group, msg_id)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
