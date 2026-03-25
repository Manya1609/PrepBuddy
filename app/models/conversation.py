import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlmodel import SQLModel, Field


class Conversation(SQLModel, table=True):
    __tablename__ = "conversations"

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(Integer, primary_key=True, autoincrement=True),
    )
    user_id: UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), index=True)
    )
    session_id: str = Field(sa_column=Column(String(100), index=True))
    role: str = Field(sa_column=Column(String(20)))
    # private = only owner; partner = both partners see + agent uses combined context
    session_type: str = Field(
        default="private", sa_column=Column(String(20), default="private")
    )
    content: str = Field(sa_column=Column(String))
    created_at: Optional[datetime.datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), server_default=func.now()),
    )
