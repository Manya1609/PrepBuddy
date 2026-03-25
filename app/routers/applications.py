from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.session import get_db
from app.models.user import User
from app.models.application import Application
from app.schemas.application import ApplicationCreate, ApplicationUpdate, ApplicationResponse
from app.core.security import get_current_user

router = APIRouter(prefix="/api/applications", tags=["applications"])


@router.post("", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
async def create_application(
    payload: ApplicationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    app = Application(user_id=current_user.id, **payload.model_dump())
    db.add(app)
    await db.commit()
    await db.refresh(app)
    return app


@router.get("", response_model=list[ApplicationResponse])
async def get_applications(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Application).where(Application.user_id == current_user.id).order_by(Application.date_applied.desc())
    )
    return result.scalars().all()


class LinkedInSearchRequest(BaseModel):
    query: str
    location: str = ""


@router.post("/search-linkedin")
async def search_linkedin_jobs(
    payload: LinkedInSearchRequest,
    current_user: User = Depends(get_current_user),
):
    """Search for jobs matching the given criteria."""
    from app.agents.specialists import build_specialist_tools  # noqa: PLC0415
    from langchain_core.messages import HumanMessage  # noqa: PLC0415

    query = payload.query.strip()
    if payload.location.strip():
        query = f"{query} in {payload.location.strip()}"

    # Find the job_search_agent tool from the specialist list
    tools = build_specialist_tools(str(current_user.id))
    job_search_tool = next((t for t in tools if t.name == "job_search_agent"), None)

    if job_search_tool is None:
        raise HTTPException(status_code=503, detail="job_search_agent not available")

    try:
        result = await job_search_tool.ainvoke({"query": query})
        return {"results": result}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.patch("/{app_id}", response_model=ApplicationResponse)
async def update_application(
    app_id: int,
    payload: ApplicationUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Application).where(Application.id == app_id, Application.user_id == current_user.id)
    )
    application = result.scalar_one_or_none()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(application, field, value)
    await db.commit()
    await db.refresh(application)
    return application
