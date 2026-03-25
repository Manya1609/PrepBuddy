from __future__ import annotations

import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class SkillCreate(BaseModel):
    skill_name: str
    category: Optional[str] = None          # technical / behavioral / domain
    current_level: int = 1                  # 1-5
    target_level: int = 5                   # 1-5
    required_for_role: bool = False
    last_practiced: Optional[datetime.date] = None


class SkillUpdate(BaseModel):
    current_level: Optional[int] = None
    target_level: Optional[int] = None
    category: Optional[str] = None
    required_for_role: Optional[bool] = None
    last_practiced: Optional[datetime.date] = None


class SkillResponse(BaseModel):
    id: int
    user_id: UUID
    skill_name: str
    category: Optional[str]
    current_level: int
    target_level: int
    required_for_role: bool
    last_practiced: Optional[datetime.date]
    created_at: datetime.datetime

    model_config = {"from_attributes": True}


class SkillSuggestion(BaseModel):
    """Returned by GET /api/skills/suggest — not persisted until user accepts."""
    skill_name: str
    category: str
    target_level: int
    reason: str
