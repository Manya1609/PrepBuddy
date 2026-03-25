"""
Mock AI Interview router.

Endpoints:
  GET  /api/interview/questions              — fetch questions from web + docs + AI
  POST /api/interview/sessions               — start a new mock session
  POST /api/interview/sessions/{id}/respond  — submit answer, get AI feedback + next Q
  GET  /api/interview/sessions/{id}/report   — full debrief for a completed session
  GET  /api/interview/sessions               — list all sessions for the current user
  POST /api/interview/transcribe             — STT: audio blob → text (Whisper)
  GET  /api/interview/tts                    — TTS: text → audio/mpeg stream
"""
from __future__ import annotations

import io
import logging
from datetime import datetime
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.interview import InterviewSession, InterviewTurn
from app.models.user import User
from app.services.interview_service import (
    evaluate_answer,
    fetch_interview_questions,
    generate_session_report,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/interview", tags=["interview"])


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class CreateSessionRequest(BaseModel):
    role: str
    company: Optional[str] = None
    interview_type: str = "behavioral"   # behavioral | technical | system_design | hr
    difficulty: str = "medium"           # easy | medium | hard
    total_questions: int = 5
    application_id: Optional[int] = None


class AnswerRequest(BaseModel):
    answer: str
    question_index: int


# ---------------------------------------------------------------------------
# Question bank
# ---------------------------------------------------------------------------

@router.get("/questions")
async def get_interview_questions(
    role: str,
    company: Optional[str] = None,
    interview_type: str = "behavioral",
    difficulty: str = "medium",
    count: int = 10,
    current_user: User = Depends(get_current_user),
):
    """
    Fetch real interview questions from:
      1. Web (Glassdoor, Blind, LeetCode, levels.fyi via Tavily)
      2. User's own uploaded JDs and notes (RAG)
      3. AI-generated questions to fill remaining slots
    """
    settings = get_settings()
    count = min(count, settings.INTERVIEW_MAX_QUESTIONS)
    return await fetch_interview_questions(
        role=role,
        company=company,
        interview_type=interview_type,
        count=count,
        user_id=str(current_user.id),
        difficulty=difficulty,
    )


# ---------------------------------------------------------------------------
# Session lifecycle
# ---------------------------------------------------------------------------

@router.post("/sessions")
async def create_session(
    req: CreateSessionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Start a new mock interview session and return the first question."""
    settings = get_settings()
    total = min(req.total_questions, settings.INTERVIEW_MAX_QUESTIONS)

    session = InterviewSession(
        user_id=current_user.id,
        role=req.role,
        company=req.company,
        interview_type=req.interview_type,
        difficulty=req.difficulty,
        total_questions=total,
        application_id=req.application_id,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    # Pre-fetch questions and store the first one
    question_data = await fetch_interview_questions(
        role=req.role,
        company=req.company,
        interview_type=req.interview_type,
        count=total,
        user_id=str(current_user.id),
        difficulty=req.difficulty,
    )
    questions = question_data["questions"]
    if not questions:
        raise HTTPException(status_code=500, detail="Could not generate interview questions.")

    first_q = questions[0]
    turn = InterviewTurn(
        session_id=session.id,
        question_index=0,
        question=first_q["question"],
        question_source=first_q.get("source", "ai_generated"),
        source_url=first_q.get("url"),
    )
    db.add(turn)

    # Cache all questions in subsequent turns so we don't re-fetch each round
    for idx, q in enumerate(questions[1:], start=1):
        db.add(InterviewTurn(
            session_id=session.id,
            question_index=idx,
            question=q["question"],
            question_source=q.get("source", "ai_generated"),
            source_url=q.get("url"),
        ))

    await db.commit()

    return {
        "session_id": session.id,
        "first_question": first_q,
        "total_questions": total,
        "sources": question_data["sources"],
    }


@router.post("/sessions/{session_id}/respond")
async def submit_answer(
    session_id: int,
    req: AnswerRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Submit an answer to the current question.
    Returns AI feedback and the next question (or signals completion).
    """
    session = await db.get(InterviewSession, session_id)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Session not found.")
    if session.status != "active":
        raise HTTPException(status_code=400, detail="Session is not active.")

    result = await db.exec(
        select(InterviewTurn)
        .where(InterviewTurn.session_id == session_id)
        .where(InterviewTurn.question_index == req.question_index)
    )
    turn = result.first()
    if not turn:
        raise HTTPException(status_code=404, detail="Question not found.")

    # Evaluate
    feedback = await evaluate_answer(
        question=turn.question,
        answer=req.answer,
        role=session.role,
        company=session.company,
        interview_type=session.interview_type,
        user_id=str(current_user.id),
    )

    # Persist answer + feedback
    turn.user_answer = req.answer
    turn.ai_feedback = feedback.get("feedback")
    turn.score = feedback.get("score")
    turn.strengths = feedback.get("strengths")
    turn.improvements = feedback.get("improvements")
    turn.answered_at = datetime.utcnow()
    db.add(turn)

    # Advance
    session.current_question_index = req.question_index + 1
    next_question = None

    if session.current_question_index < session.total_questions:
        next_result = await db.exec(
            select(InterviewTurn)
            .where(InterviewTurn.session_id == session_id)
            .where(InterviewTurn.question_index == session.current_question_index)
        )
        next_turn = next_result.first()
        if next_turn:
            next_question = {
                "question": next_turn.question,
                "source": next_turn.question_source,
                "url": next_turn.source_url,
            }
    else:
        session.status = "completed"
        session.completed_at = datetime.utcnow()

    db.add(session)
    await db.commit()

    return {
        "feedback": feedback,
        "next_question": next_question,
        "is_complete": session.status == "completed",
        "questions_done": session.current_question_index,
        "total_questions": session.total_questions,
    }


@router.get("/sessions/{session_id}/report")
async def get_report(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Generate and return the full debrief report for a completed session."""
    session = await db.get(InterviewSession, session_id)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Session not found.")

    result = await db.exec(
        select(InterviewTurn)
        .where(InterviewTurn.session_id == session_id)
        .order_by(InterviewTurn.question_index)
    )
    turns = list(result.all())

    report = await generate_session_report(session=session, turns=turns)

    session.overall_score = report.get("overall_score")
    session.ai_feedback_summary = report.get("summary")
    db.add(session)
    await db.commit()

    return report


@router.get("/sessions")
async def list_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all mock interview sessions for the current user, newest first."""
    result = await db.exec(
        select(InterviewSession)
        .where(InterviewSession.user_id == current_user.id)
        .order_by(InterviewSession.started_at.desc())
    )
    return result.all()


# ---------------------------------------------------------------------------
# Voice: STT (Whisper) + TTS (OpenAI)
# ---------------------------------------------------------------------------

@router.post("/transcribe")
async def transcribe_audio(
    audio: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    """
    Receive an audio file (webm / wav / mp4 / m4a) and return transcribed text
    using OpenAI Whisper.  Routes through APIM proxy when configured.
    """
    settings = get_settings()
    audio_bytes = await audio.read()

    if settings.APIM_BASE_URL:
        base_url = settings.APIM_BASE_URL.rstrip("/")
        headers = {"Ocp-Apim-Subscription-Key": settings.APIM_SUBSCRIPTION_KEY}
    elif settings.OPENAI_API_KEY:
        base_url = "https://api.openai.com/v1"
        headers = {"Authorization": f"Bearer {settings.OPENAI_API_KEY}"}
    else:
        raise HTTPException(
            status_code=503,
            detail="No STT backend configured. Set APIM_BASE_URL or OPENAI_API_KEY.",
        )

    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            f"{base_url}/audio/transcriptions",
            headers=headers,
            files={"file": (audio.filename or "audio.webm", audio_bytes, audio.content_type or "audio/webm")},
            data={"model": settings.WHISPER_MODEL},
        )
        if not resp.is_success:
            logger.error("Whisper API error %s: %s", resp.status_code, resp.text)
            raise HTTPException(status_code=502, detail="Transcription service error.")

    return {"text": resp.json().get("text", "")}


@router.get("/tts")
async def text_to_speech(
    text: str,
    current_user: User = Depends(get_current_user),
):
    """
    Convert text to speech using OpenAI TTS.
    Returns audio/mpeg stream so the frontend can play it directly.
    """
    settings = get_settings()

    if settings.APIM_BASE_URL:
        base_url = settings.APIM_BASE_URL.rstrip("/")
        headers = {
            "Content-Type": "application/json",
            "Ocp-Apim-Subscription-Key": settings.APIM_SUBSCRIPTION_KEY,
        }
    elif settings.OPENAI_API_KEY:
        base_url = "https://api.openai.com/v1"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
        }
    else:
        raise HTTPException(
            status_code=503,
            detail="No TTS backend configured. Set APIM_BASE_URL or OPENAI_API_KEY.",
        )

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            f"{base_url}/audio/speech",
            headers=headers,
            json={
                "model": "tts-1",
                "voice": settings.OPENAI_TTS_VOICE,
                "input": text[:4096],
            },
        )
        if not resp.is_success:
            logger.error("TTS API error %s: %s", resp.status_code, resp.text)
            raise HTTPException(status_code=502, detail="TTS service error.")
        audio_content = resp.content

    return StreamingResponse(
        io.BytesIO(audio_content),
        media_type="audio/mpeg",
        headers={"Content-Disposition": "inline; filename=question.mp3"},
    )
