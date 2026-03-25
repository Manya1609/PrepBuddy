import asyncio
import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.session import get_db
from app.models.user import User
from app.models.goal import Goal
from app.schemas.goal import GoalCreate, GoalUpdate, GoalResponse, GoalSuggestion
from app.core.security import get_current_user
from app.services.context import build_user_context
from app.agents import goal_suggester

router = APIRouter(prefix="/api/goals", tags=["goals"])


@router.post("", response_model=GoalResponse, status_code=status.HTTP_201_CREATED)
async def create_goal(
    payload: GoalCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    goal = Goal(user_id=current_user.id, **payload.model_dump())
    db.add(goal)
    await db.commit()
    await db.refresh(goal)
    return goal


@router.get("", response_model=list[GoalResponse])
async def get_goals(
    date: datetime.date | None = None,
    status: str | None = None,
    weekly_goal_id: int | None = None,
    partner: bool = False,              # if true, return partner's goals instead
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    target_user_id = current_user.id
    if partner:
        if not current_user.partner_id:
            return []
        target_user_id = current_user.partner_id

    query = select(Goal).where(Goal.user_id == target_user_id)
    if date:
        query = query.where(Goal.date == date)
    if status:
        query = query.where(Goal.status == status)
    if weekly_goal_id is not None:
        query = query.where(Goal.weekly_goal_id == weekly_goal_id)
    query = query.order_by(Goal.date.desc())
    result = await db.execute(query)
    return result.scalars().all()


@router.patch("/{goal_id}", response_model=GoalResponse)
async def update_goal(
    goal_id: int,
    payload: GoalUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Goal).where(Goal.id == goal_id, Goal.user_id == current_user.id)
    )
    goal = result.scalar_one_or_none()
    if not goal:
        raise HTTPException(status_code=404, detail="Goal not found")

    goal.status = payload.status
    if payload.status == "completed":
        goal.completed_at = datetime.datetime.now(datetime.timezone.utc)
    elif payload.status != "completed":
        goal.completed_at = None
    await db.commit()
    await db.refresh(goal)
    return goal


@router.post("/suggest", response_model=list[GoalSuggestion])
async def suggest_goals(
    focus_area: str = "",
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Use the planner LLM (Claude Sonnet) to suggest goals for today.
    Suggestions are NOT saved — the client accepts/rejects them individually.
    """
    user_context = await build_user_context(db, current_user)
    suggestions = await asyncio.to_thread(
        goal_suggester.suggest_goals,
        user_context=user_context,
        user_name=current_user.name,
        target_role=current_user.target_role,
        focus_area=focus_area,
    )
    return suggestions
