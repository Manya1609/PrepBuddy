import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import Column, Integer, Float, String, Date, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import ARRAY, UUID as PG_UUID
from sqlmodel import SQLModel, Field


class DailyLog(SQLModel, table=True):
    __tablename__ = "daily_logs"

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(Integer, primary_key=True, autoincrement=True),
    )
    user_id: UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), index=True)
    )
    date: datetime.date = Field(sa_column=Column(Date))
    # ARRAY is PostgreSQL-specific — sa_column required here
    topics: list = Field(
        default_factory=list, sa_column=Column(ARRAY(String), default=list)
    )
    hours_spent: float = Field(default=0.0, sa_column=Column(Float, default=0.0))
    problems_solved: int = Field(default=0, sa_column=Column(Integer, default=0))
    mood_score: Optional[int] = Field(
        default=None, sa_column=Column(Integer, nullable=True)
    )
    notes: Optional[str] = Field(
        default=None, sa_column=Column(String, nullable=True)
    )
    created_at: Optional[datetime.datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), server_default=func.now()),
    )
