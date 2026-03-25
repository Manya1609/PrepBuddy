import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlmodel import SQLModel, Field


class Document(SQLModel, table=True):
    __tablename__ = "documents"

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(Integer, primary_key=True, autoincrement=True),
    )
    user_id: UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), index=True)
    )
    doc_type: str = Field(sa_column=Column(String(50)))
    filename: str = Field(sa_column=Column(String(255)))
    raw_text: Optional[str] = Field(
        default=None, sa_column=Column(String, nullable=True)
    )
    qdrant_collection: Optional[str] = Field(
        default=None, sa_column=Column(String(100), nullable=True)
    )
    # private = only owner; shared = partner can also search/read this document
    visibility: str = Field(
        default="private", sa_column=Column(String(20), default="private")
    )
    created_at: Optional[datetime.datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), server_default=func.now()),
    )
