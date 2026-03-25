from __future__ import annotations

import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class WeeklyGoalCreate(BaseModel):
    week_start: datetime.date          # must be a Monday (caller ensures this)
    title: str
    description: Optional[str] = None
    category: Optional[str] = None
    priority: str = "med"              # high/med/low


class WeeklyGoalUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None                    # open/in_progress/done/dropped
    priority: Optional[str] = None
    # When completing a weekly goal, pass skill IDs to bump their current_level by 1
    skill_ids_improved: list[int] = []


class WeeklyGoalResponse(BaseModel):
    id: int
    user_id: UUID
    week_start: datetime.date
    title: str
    description: Optional[str]
    category: Optional[str]
    priority: str
    status: str
    created_at: datetime.datetime

    # injected by the router: count of linked daily goals and how many are completed
    daily_total: int = 0
    daily_done: int = 0

    class Config:
        from_attributes = True
