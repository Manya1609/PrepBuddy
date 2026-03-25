"""
Practice mode — find interview questions for a specific company and topic.

Combines:
  1. Tavily web search for real questions shared on Glassdoor, LeetCode, Blind, etc.
  2. Semantic search over the user's own documents (notes, feedback, JDs).

GET /api/practice/questions?company=Stripe&topic=system+design
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.services import rag

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/practice", tags=["practice"])


@router.get("/questions")
async def get_practice_questions(
    topic: str = Query(..., description="Skill or topic to practise (e.g. 'dynamic programming', 'system design')"),
    company: str = Query("", description="Company name for role-specific questions (optional)"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Returns:
      - web_questions: questions found via web search (Tavily)
      - doc_hits: relevant excerpts from the user's own documents
    """
    from app.core.config import get_settings  # noqa: PLC0415
    settings = get_settings()

    web_questions: list[dict] = []
    doc_hits: list[dict] = []

    # 1. Web search for interview questions
    if settings.TAVILY_API_KEY:
        try:
            from tavily import TavilyClient  # noqa: PLC0415
            client = TavilyClient(api_key=settings.TAVILY_API_KEY)

            if company:
                query = f"{company} interview questions {topic} site:glassdoor.com OR site:leetcode.com OR site:blind.com OR site:levels.fyi"
            else:
                query = f"interview questions {topic} software engineering examples answers"

            result = client.search(query=query, max_results=8, search_depth="advanced")
            for r in result.get("results", []):
                web_questions.append({
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "snippet": r.get("content", "")[:400],
                })
        except Exception as exc:
            logger.warning("Tavily practice search failed: %s", exc)

    # 2. Search user's own documents for related content
    search_query = f"{company} {topic} interview question".strip()
    hits = rag.search(query=search_query, user_id=str(current_user.id), top_k=5)
    for h in hits:
        doc_hits.append({
            "filename": h["filename"],
            "doc_type": h["doc_type"],
            "text": h["text"][:500],
            "score": round(h["score"], 3),
        })

    return {
        "topic": topic,
        "company": company or None,
        "web_questions": web_questions,
        "doc_hits": doc_hits,
    }
