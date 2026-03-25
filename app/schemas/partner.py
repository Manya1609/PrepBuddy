from __future__ import annotations

import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr


class PartnerInviteCreate(BaseModel):
    email: EmailStr                    # email of the person to invite


class PartnerInviteResponse(BaseModel):
    id: int
    from_user_id: UUID
    to_email: str
    status: str                        # pending/accepted/declined
    created_at: datetime.datetime

    class Config:
        from_attributes = True


class PartnerInviteEnriched(BaseModel):
    """Invite enriched with the sender's display name and email."""
    id: int
    from_user_id: UUID
    from_user_name: str
    from_user_email: str
    to_email: str
    status: str
    created_at: datetime.datetime

    class Config:
        from_attributes = True


class PartnerInfo(BaseModel):
    """Summary of the linked partner shown on the dashboard."""
    id: UUID
    name: str
    email: str
    target_role: Optional[str]
    current_role: Optional[str]
