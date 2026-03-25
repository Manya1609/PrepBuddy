import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import Column, Integer, String, Date, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlmodel import SQLModel, Field


class WeeklyGoal(SQLModel, table=True):
    __tablename__ = "weekly_goals"

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(Integer, primary_key=True, autoincrement=True),
    )
    user_id: UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), index=True)
    )
    # week_start is always the Monday of that week (ISO weekday 1)
    week_start: datetime.date = Field(sa_column=Column(Date, index=True))
    title: str = Field(sa_column=Column(String))
    description: Optional[str] = Field(
        default=None, sa_column=Column(String, nullable=True)
    )
    category: Optional[str] = Field(
        default=None, sa_column=Column(String(50), nullable=True)
    )
    priority: str = Field(default="med", sa_column=Column(String(10), default="med"))
    status: str = Field(default="open", sa_column=Column(String(20), default="open"))
    created_at: Optional[datetime.datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), server_default=func.now()),
    )
