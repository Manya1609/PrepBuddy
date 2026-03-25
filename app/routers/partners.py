"""
Partner management — invite, accept, unlink, and view partner progress.

Flow:
  1. POST /api/partners/invite     {email}   → creates PartnerInvite (status=pending)
  2. GET  /api/partners/invites              → list pending invites addressed to me
  3. POST /api/partners/accept     {id}      → links both users; status=accepted
  4. POST /api/partners/decline    {id}      → declines invite; status=declined
  5. GET  /api/partners/me                   → my current partner info + their progress
  6. DELETE /api/partners                    → unlink both users

Partner visibility rules (enforced here and in other routers):
  - documents with visibility="shared" are readable by partner
  - notes with visibility="shared" are readable by partner
  - conversations with session_type="partner" are readable by partner
  - goals, skills, weekly_goals are always readable by partner (read-only)
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.goal import Goal
from app.models.partner_invite import PartnerInvite
from app.models.skill import Skill
from app.models.user import User
from app.models.weekly_goal import WeeklyGoal
from app.schemas.partner import PartnerInviteCreate, PartnerInviteResponse, PartnerInviteEnriched, PartnerInfo

router = APIRouter(prefix="/api/partners", tags=["partners"])


# ---------------------------------------------------------------------------
# Invite
# ---------------------------------------------------------------------------

@router.post("/invite", response_model=PartnerInviteResponse)
async def invite_partner(
    payload: PartnerInviteCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if str(payload.email).lower() == current_user.email.lower():
        raise HTTPException(400, "Cannot invite yourself")
    if current_user.partner_id:
        raise HTTPException(400, "You are already linked with a partner. Unlink first.")

    # Check target user exists
    target = (await db.execute(
        select(User).where(User.email == payload.email)
    )).scalar_one_or_none()
    if not target:
        raise HTTPException(404, "No user found with that email")

    # Don't create duplicate pending invites
    existing = (await db.execute(
        select(PartnerInvite).where(
            PartnerInvite.from_user_id == current_user.id,
            PartnerInvite.to_email == payload.email,
            PartnerInvite.status == "pending",
        )
    )).scalar_one_or_none()
    if existing:
        raise HTTPException(400, "You already have a pending invite to this user")

    invite = PartnerInvite(
        from_user_id=current_user.id,
        to_email=str(payload.email),
    )
    db.add(invite)
    await db.commit()
    await db.refresh(invite)
    return invite


# ---------------------------------------------------------------------------
# List invites addressed to me
# ---------------------------------------------------------------------------

@router.get("/invites", response_model=list[PartnerInviteEnriched])
async def list_invites(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (await db.execute(
        select(PartnerInvite).where(
            PartnerInvite.to_email == current_user.email,
            PartnerInvite.status == "pending",
        )
    )).scalars().all()

    # Resolve sender names in one query
    sender_ids = [r.from_user_id for r in rows]
    senders: dict = {}
    if sender_ids:
        sender_rows = (await db.execute(
            select(User).where(User.id.in_(sender_ids))
        )).scalars().all()
        senders = {s.id: s for s in sender_rows}

    return [
        PartnerInviteEnriched(
            id=r.id,
            from_user_id=r.from_user_id,
            from_user_name=senders[r.from_user_id].name if r.from_user_id in senders else "Unknown",
            from_user_email=senders[r.from_user_id].email if r.from_user_id in senders else "",
            to_email=r.to_email,
            status=r.status,
            created_at=r.created_at,
        )
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Accept / Decline
# ---------------------------------------------------------------------------

@router.post("/accept/{invite_id}", response_model=PartnerInfo)
async def accept_invite(
    invite_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    invite = await _get_invite_for_me(db, invite_id, current_user.email)

    if current_user.partner_id:
        raise HTTPException(400, "You are already linked with a partner. Unlink first.")

    sender = (await db.execute(
        select(User).where(User.id == invite.from_user_id)
    )).scalar_one_or_none()
    if not sender:
        raise HTTPException(404, "Inviting user no longer exists")
    if sender.partner_id:
        raise HTTPException(400, "The inviting user is already linked with another partner")

    # Link both ways
    current_user.partner_id = sender.id
    sender.partner_id = current_user.id
    invite.status = "accepted"
    await db.commit()
    await db.refresh(sender)

    return PartnerInfo(
        id=str(sender.id),
        name=sender.name,
        email=sender.email,
        target_role=sender.target_role,
        current_role=sender.current_role,
    )


@router.post("/decline/{invite_id}", status_code=204)
async def decline_invite(
    invite_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    invite = await _get_invite_for_me(db, invite_id, current_user.email)
    invite.status = "declined"
    await db.commit()


# ---------------------------------------------------------------------------
# View my partner
# ---------------------------------------------------------------------------

@router.get("/me")
async def get_my_partner(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return partner info + a summary of their goals/skills progress."""
    if not current_user.partner_id:
        raise HTTPException(404, "No partner linked")

    partner = (await db.execute(
        select(User).where(User.id == current_user.partner_id)
    )).scalar_one_or_none()
    if not partner:
        raise HTTPException(404, "Partner account not found")

    # Partner's skills
    skills = (await db.execute(
        select(Skill).where(Skill.user_id == partner.id)
    )).scalars().all()

    # Partner's open goals (today)
    import datetime  # noqa: PLC0415
    today = datetime.date.today()
    goals = (await db.execute(
        select(Goal).where(Goal.user_id == partner.id, Goal.date == today)
    )).scalars().all()

    # Partner's current week's weekly goals
    week_start = today - datetime.timedelta(days=today.weekday())
    weekly_goals = (await db.execute(
        select(WeeklyGoal).where(
            WeeklyGoal.user_id == partner.id,
            WeeklyGoal.week_start == week_start,
        )
    )).scalars().all()

    return {
        "partner": PartnerInfo(
            id=str(partner.id),
            name=partner.name,
            email=partner.email,
            target_role=partner.target_role,
            current_role=partner.current_role,
        ),
        "skills": [
            {"skill_name": s.skill_name, "current_level": s.current_level, "target_level": s.target_level}
            for s in skills
        ],
        "today_goals": [
            {"description": g.description, "status": g.status, "priority": g.priority}
            for g in goals
        ],
        "weekly_goals": [
            {"title": wg.title, "status": wg.status, "priority": wg.priority}
            for wg in weekly_goals
        ],
    }


# ---------------------------------------------------------------------------
# Unlink
# ---------------------------------------------------------------------------

@router.delete("", status_code=204)
async def unlink_partner(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not current_user.partner_id:
        raise HTTPException(400, "No partner to unlink")

    partner = (await db.execute(
        select(User).where(User.id == current_user.partner_id)
    )).scalar_one_or_none()

    current_user.partner_id = None
    if partner:
        partner.partner_id = None
    await db.commit()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _get_invite_for_me(db: AsyncSession, invite_id: int, my_email: str) -> PartnerInvite:
    invite = (await db.execute(
        select(PartnerInvite).where(
            PartnerInvite.id == invite_id,
            PartnerInvite.to_email == my_email,
            PartnerInvite.status == "pending",
        )
    )).scalar_one_or_none()
    if not invite:
        raise HTTPException(404, "Invite not found or already actioned")
    return invite
