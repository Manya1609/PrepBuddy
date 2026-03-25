import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlmodel import SQLModel, Field


class Note(SQLModel, table=True):
    __tablename__ = "notes"

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(Integer, primary_key=True, autoincrement=True),
    )
    user_id: UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), index=True)
    )
    title: str = Field(sa_column=Column(String(200)))
    content: str = Field(sa_column=Column(String))
    # private = only owner sees it; shared = partner can also read it
    visibility: str = Field(
        default="private", sa_column=Column(String(20), default="private")
    )
    # optional link to a job application
    application_id: Optional[int] = Field(
        default=None,
        sa_column=Column(
            Integer,
            ForeignKey("applications.id", ondelete="SET NULL"),
            index=True,
            nullable=True,
        ),
    )
    created_at: Optional[datetime.datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), server_default=func.now()),
    )
    updated_at: Optional[datetime.datetime] = Field(
        default=None,
        sa_column=Column(
            DateTime(timezone=True),
            server_default=func.now(),
            onupdate=func.now(),
        ),
    )
