from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.db.session import engine
from app.routers.auth import router as auth_router
from app.routers.logs import router as logs_router
from app.routers.goals import router as goals_router
from app.routers.applications import router as applications_router
from app.routers.skills import router as skills_router
from app.routers.documents import router as documents_router
from app.routers.search import router as search_router
from app.routers.chat import router as chat_router
from app.routers.weekly_goals import router as weekly_goals_router
from app.routers.notes import router as notes_router
from app.routers.partners import router as partners_router
from app.routers.practice import router as practice_router
from app.services.qdrant import ensure_collections
from app.services.mcp_tools import start_mcp_client, stop_mcp_client



@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_collections()          # create Qdrant collections on startup if missing
    await start_mcp_client()      # connect to LinkedIn / Gmail MCP servers (if enabled)
    yield
    await stop_mcp_client()
    await engine.dispose()


app = FastAPI(title="DuoAssistant API", lifespan=lifespan)

app.include_router(auth_router)
app.include_router(logs_router)
app.include_router(goals_router)
app.include_router(applications_router)
app.include_router(skills_router)
app.include_router(documents_router)
app.include_router(search_router)
app.include_router(chat_router)
app.include_router(weekly_goals_router)
app.include_router(notes_router)
app.include_router(partners_router)
app.include_router(practice_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
