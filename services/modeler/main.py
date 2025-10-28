
import sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "common")))
import os, json, asyncio, math
import redis.asyncio as redis
from vip_common.schemas import EnrichedPost, Alert
from datetime import datetime, timezone

STREAM_IN = "enriched_posts"
STREAM_OUT = "alerts"

def score_threat(ep: EnrichedPost):
    score = 0.0
    reasons = []
    if ep.toxicity > 0.1:
        score += min(0.5, ep.toxicity * 0.6)
        reasons.append(f"toxicity={ep.toxicity:.2f}")
    if ep.weapon_words:
        score += 0.3; reasons.append(f"weapon_words={ep.weapon_words}")
    if ep.has_time_place_hint:
        score += 0.25; reasons.append("time/place hint")
    if ep.vip_matches:
        score += 0.2; reasons.append(f"targets={ep.vip_matches}")
    return min(1.0, score), reasons

def score_impersonation(ep: EnrichedPost):
    s = 0.0; reasons = []
    if ep.impersonation_hints.get("claims_official"):
        s += 0.5; reasons.append("claims_official")
    if ep.impersonation_hints.get("looks_like_official"):
        s += 0.3; reasons.append("handle resembles official")
    return min(1.0, s), reasons

def score_misinfo(ep: EnrichedPost):
    # naive heuristic for demo: keywords + sensational phrases
    t = ep.text.lower()
    s = 0.0; reasons = []
    if any(k in t for k in ["fake", "totally fake", "resigned", "giveaway", "not a scam"]):
        s += 0.5; reasons.append("sensational/misinfo keywords")
    # low sentiment with no evidence → tiny bump
    if ep.sentiment < -0.3 and not ep.weapon_words:
        s += 0.1; reasons.append("negative sentiment")
    return min(1.0, s), reasons

async def process_one(r, msg_id, payload):
    ep = EnrichedPost.model_validate_json(payload["payload"])
    categories = []
    alerts = []
    thr, tr = score_threat(ep)
    if thr >= 0.6:
        categories.append(("threat", thr, tr))
    imp, ir = score_impersonation(ep)
    if imp >= 0.6:
        categories.append(("impersonation", imp, ir))
    mis, mr = score_misinfo(ep)
    if mis >= 0.6:
        categories.append(("misinfo", mis, mr))

    for cat, score, rationale in categories:
        alert = Alert(
            id=f"{ep.id}:{cat}",
            post_id=ep.id,
            platform=ep.platform,
            created_at=datetime.now(timezone.utc),
            category=cat,
            risk_score=score,
            vip_targets=ep.vip_matches,
            rationale=rationale,
            payload=ep.model_dump()
        )
        await r.xadd(STREAM_OUT, {"payload": alert.model_dump_json()})
    return len(categories)

async def main():
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    r = redis.from_url(redis_url)
    group = "model_group"
    consumer = "model_1"
    try:
        await r.xgroup_create(STREAM_IN, group, id="$", mkstream=True)
    except Exception:
        pass
    print(f"[modeler] consuming {STREAM_IN} → producing {STREAM_OUT}")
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
