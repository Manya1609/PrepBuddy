import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import Column, Integer, String, Date, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlmodel import SQLModel, Field


class Goal(SQLModel, table=True):
    __tablename__ = "goals"

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(Integer, primary_key=True, autoincrement=True),
    )
    user_id: UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), index=True)
    )
    date: datetime.date = Field(sa_column=Column(Date))
    description: str = Field(sa_column=Column(String))
    category: Optional[str] = Field(
        default=None, sa_column=Column(String(50), nullable=True)
    )
    priority: str = Field(default="med", sa_column=Column(String(10), default="med"))
    status: str = Field(
        default="pending", sa_column=Column(String(20), default="pending")
    )
    source: str = Field(
        default="self", sa_column=Column(String(20), default="self")
    )
    reason: Optional[str] = Field(
        default=None, sa_column=Column(String, nullable=True)
    )
    weekly_goal_id: Optional[int] = Field(
        default=None,
        sa_column=Column(
            Integer,
            ForeignKey("weekly_goals.id", ondelete="SET NULL"),
            index=True,
            nullable=True,
        ),
    )
    completed_at: Optional[datetime.datetime] = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    created_at: Optional[datetime.datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), server_default=func.now()),
    )
