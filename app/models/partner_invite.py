import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlmodel import SQLModel, Field


class PartnerInvite(SQLModel, table=True):
    """
    Tracks a partnership invitation from one user to another (by email).

    Flow:
      1. User A calls POST /api/partners/invite  {email: "b@example.com"}
         → creates PartnerInvite(from_user_id=A, to_email="b@...", status="pending")
      2. User B calls POST /api/partners/accept  {invite_id: ...}
         → sets status="accepted", sets user_a.partner_id=B and user_b.partner_id=A
      3. Either user can call DELETE /api/partners  to unlink (sets both partner_ids to NULL)
    """

    __tablename__ = "partner_invites"

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(Integer, primary_key=True, autoincrement=True),
    )
    from_user_id: UUID = Field(
        sa_column=Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), index=True)
    )
    to_email: str = Field(sa_column=Column(String(255), index=True))
    status: str = Field(
        default="pending", sa_column=Column(String(20), default="pending")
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
