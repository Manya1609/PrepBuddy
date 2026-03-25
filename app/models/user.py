import datetime
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import Column, String, DateTime, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlmodel import SQLModel, Field


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: Optional[UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4),
    )
    name: str = Field(sa_column=Column(String(100)))
    email: str = Field(sa_column=Column(String(255), unique=True, index=True))
    hashed_password: str = Field(sa_column=Column(String(255)))
    partner_id: Optional[UUID] = Field(
        default=None,
        sa_column=Column(PG_UUID(as_uuid=True), nullable=True),
    )
    target_role: Optional[str] = Field(
        default=None, sa_column=Column(String(100), nullable=True)
    )
    current_role: Optional[str] = Field(
        default=None, sa_column=Column(String(100), nullable=True)
    )
    experience_level: Optional[str] = Field(
        default=None, sa_column=Column(String(50), nullable=True)
    )
    created_at: Optional[datetime.datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), server_default=func.now()),
    )
