import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import Column, Integer, String, Boolean, Date, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlmodel import SQLModel, Field


class Skill(SQLModel, table=True):
    __tablename__ = "skills"

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(Integer, primary_key=True, autoincrement=True),
    )
    user_id: UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), index=True)
    )
    skill_name: str = Field(sa_column=Column(String(100)))
    category: Optional[str] = Field(
        default=None, sa_column=Column(String(50), nullable=True)
    )
    current_level: int = Field(default=1, sa_column=Column(Integer, default=1))
    target_level: int = Field(default=5, sa_column=Column(Integer, default=5))
    required_for_role: bool = Field(
        default=False, sa_column=Column(Boolean, default=False)
    )
    last_practiced: Optional[datetime.date] = Field(
        default=None, sa_column=Column(Date, nullable=True)
    )
    created_at: Optional[datetime.datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), server_default=func.now()),
    )
