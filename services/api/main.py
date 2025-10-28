import os, json, asyncio
from datetime import datetime
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel
import sqlalchemy as sa
from sqlalchemy.orm import sessionmaker, declarative_base
import redis.asyncio as redis

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql+psycopg://vip:vip@localhost:5432/vipdb")
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

engine = sa.create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()

class Alert(Base):
    __tablename__ = "alerts"
    id = sa.Column(sa.String, primary_key=True)
    post_id = sa.Column(sa.String, index=True)
    platform = sa.Column(sa.String)
    created_at = sa.Column(sa.DateTime)
    category = sa.Column(sa.String, index=True)
    risk_score = sa.Column(sa.Float)
    vip_targets = sa.Column(sa.Text)   # JSON
    rationale = sa.Column(sa.Text)     # JSON
    payload = sa.Column(sa.Text)       # JSON

Base.metadata.create_all(bind=engine)

app = FastAPI(title="VIP Monitor API", version="0.1.0")

async def consume_alerts():
    r = redis.from_url(REDIS_URL)
    group="api_group"; consumer="api_1"
    stream="alerts"
    try:
        await r.xgroup_create(stream, group, id="$", mkstream=True)
    except Exception:
        pass
    print("[api] background consumer started")
    while True:
        resp = await r.xreadgroup(group, consumer, streams={stream: ">"}, count=20, block=5000)
        if not resp: 
            continue
        for _, msgs in resp:
            with SessionLocal() as s:
                for msg_id, payload in msgs:
                    data = json.loads(payload["payload"])
                    a = Alert(
                        id=data["id"],
                        post_id=data["post_id"],
                        platform=data["platform"],
                        created_at=datetime.fromisoformat(data["created_at"].replace("Z","+00:00")) if isinstance(data["created_at"], str) else datetime.utcnow(),
                        category=data["category"],
                        risk_score=data["risk_score"],
                        vip_targets=json.dumps(data.get("vip_targets", [])),
                        rationale=json.dumps(data.get("rationale", [])),
                        payload=json.dumps(data.get("payload", {}))
                    )
                    s.merge(a)
                s.commit()
                for msg_id, _ in msgs:
                    await r.xack(stream, group, msg_id)

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(consume_alerts())

class AlertOut(BaseModel):
    id: str
    post_id: str
    platform: str
    created_at: datetime
    category: str
    risk_score: float
    vip_targets: list[str]
    rationale: list[str]

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/alerts", response_model=list[AlertOut])
def list_alerts(limit: int = 50, category: str | None = None):
    with SessionLocal() as s:
        q = sa.select(Alert).order_by(Alert.created_at.desc()).limit(limit)
        if category:
            q = sa.select(Alert).where(Alert.category==category).order_by(Alert.created_at.desc()).limit(limit)
        res = s.execute(q).scalars().all()
        out = []
        for a in res:
            out.append(AlertOut(
                id=a.id,
                post_id=a.post_id,
                platform=a.platform,
                created_at=a.created_at,
                category=a.category,
                risk_score=a.risk_score,
                vip_targets=json.loads(a.vip_targets or "[]"),
                rationale=json.loads(a.rationale or "[]"),
            ))
        return out

@app.get("/alerts/{alert_id}")
def get_alert(alert_id: str):
    with SessionLocal() as s:
        a = s.get(Alert, alert_id)
        if not a: raise HTTPException(404, "not found")
        return {
            "id": a.id,
            "post_id": a.post_id,
            "platform": a.platform,
            "created_at": a.created_at.isoformat(),
            "category": a.category,
            "risk_score": a.risk_score,
            "vip_targets": json.loads(a.vip_targets or "[]"),
            "rationale": json.loads(a.rationale or "[]"),
            "payload": json.loads(a.payload or "{}"),
        }
