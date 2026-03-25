import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import Column, Integer, String, Date, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlmodel import SQLModel, Field


class Application(SQLModel, table=True):
    __tablename__ = "applications"

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(Integer, primary_key=True, autoincrement=True),
    )
    user_id: UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), index=True)
    )
    company: str = Field(sa_column=Column(String(100)))
    role: str = Field(sa_column=Column(String(100)))
    date_applied: datetime.date = Field(sa_column=Column(Date))
    status: str = Field(default="applied", sa_column=Column(String(20), default="applied"))
    interview_rounds_cleared: int = Field(
        default=0, sa_column=Column(Integer, default=0)
    )
    notes: Optional[str] = Field(
        default=None, sa_column=Column(String, nullable=True)
    )
    job_url: Optional[str] = Field(
        default=None, sa_column=Column(String, nullable=True)
    )
    prep_notes: Optional[str] = Field(
        default=None, sa_column=Column(String, nullable=True)
    )
    next_step: Optional[str] = Field(
        default=None, sa_column=Column(String, nullable=True)
    )
    next_step_date: Optional[datetime.date] = Field(
        default=None, sa_column=Column(Date, nullable=True)
    )
    created_at: Optional[datetime.datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), server_default=func.now()),
    )
