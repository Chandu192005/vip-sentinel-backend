from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

class RawPost(BaseModel):
    id: str
    platform: str
    author_handle: str
    author_id: str
    created_at: datetime
    text: str
    lang: str | None = None
    media: List[str] = []
    extra: Dict[str, Any] = {}

class EnrichedPost(BaseModel):
    id: str
    platform: str
    created_at: datetime
    text: str
    lang: str
    vip_matches: List[str] = Field(default_factory=list)
    sentiment: float = 0.0
    toxicity: float = 0.0
    has_time_place_hint: bool = False
    weapon_words: List[str] = Field(default_factory=list)
    impersonation_hints: Dict[str, Any] = Field(default_factory=dict)
    features: Dict[str, Any] = Field(default_factory=dict)
    source: RawPost | None = None

class Alert(BaseModel):
    id: str
    post_id: str
    platform: str
    created_at: datetime
    category: str  # threat | impersonation | misinfo
    risk_score: float
    vip_targets: List[str] = Field(default_factory=list)
    rationale: List[str] = Field(default_factory=list)
    payload: Dict[str, Any] = Field(default_factory=dict)
