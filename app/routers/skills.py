from __future__ import annotations

import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.session import get_db
from app.models.user import User
from app.models.skill import Skill
from app.schemas.skill import SkillCreate, SkillUpdate, SkillResponse, SkillSuggestion
from app.core.security import get_current_user

router = APIRouter(prefix="/api/skills", tags=["skills"])


@router.post("", response_model=SkillResponse, status_code=status.HTTP_201_CREATED)
async def create_skill(
    payload: SkillCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    skill = Skill(user_id=current_user.id, **payload.model_dump())
    db.add(skill)
    await db.commit()
    await db.refresh(skill)
    return skill


@router.post("/bulk", response_model=list[SkillResponse], status_code=status.HTTP_201_CREATED)
async def bulk_create_skills(
    payload: list[SkillCreate],
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create multiple skills at once (e.g. accepting AI suggestions)."""
    skills = [Skill(user_id=current_user.id, **s.model_dump()) for s in payload]
    db.add_all(skills)
    await db.commit()
    for s in skills:
        await db.refresh(s)
    return skills


@router.get("", response_model=list[SkillResponse])
async def get_skills(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Skill).where(Skill.user_id == current_user.id).order_by(Skill.skill_name)
    )
    return result.scalars().all()


@router.get("/suggest", response_model=list[SkillSuggestion])
async def suggest_skills(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Use LLM to suggest skills the user needs for their target role.
    Considers current skill levels so it doesn't repeat what they already have.
    """
    if not current_user.target_role:
        raise HTTPException(
            status_code=400,
            detail="Set a target role in your profile before requesting skill suggestions.",
        )

    # Load current skills to pass as context (multi-column select — uses execute)
    rows = (await db.execute(
        select(Skill.skill_name, Skill.current_level, Skill.target_level)
        .where(Skill.user_id == current_user.id)
    )).all()
    current_skills = [{"skill_name": r.skill_name, "current_level": r.current_level, "target_level": r.target_level} for r in rows]

    from app.services.skill_suggester import suggest_skills as _suggest  # noqa: PLC0415
    suggestions = _suggest(current_user.target_role, current_skills)

    return [SkillSuggestion(**s) for s in suggestions]


@router.patch("/{skill_id}", response_model=SkillResponse)
async def update_skill(
    skill_id: int,
    payload: SkillUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Skill).where(Skill.id == skill_id, Skill.user_id == current_user.id)
    )
    skill = result.scalar_one_or_none()
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")

    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(skill, field, value)
    await db.commit()
    await db.refresh(skill)
    return skill


@router.post("/{skill_id}/practiced", response_model=SkillResponse)
async def mark_practiced(
    skill_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Mark a skill as practiced today (updates last_practiced date)."""
    result = await db.execute(
        select(Skill).where(Skill.id == skill_id, Skill.user_id == current_user.id)
    )
    skill = result.scalar_one_or_none()
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")

    skill.last_practiced = datetime.date.today()
    await db.commit()
    await db.refresh(skill)
    return skill


@router.delete("/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_skill(
    skill_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Skill).where(Skill.id == skill_id, Skill.user_id == current_user.id)
    )
    skill = result.scalar_one_or_none()
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")

    await db.delete(skill)
    await db.commit()
