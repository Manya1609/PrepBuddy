from datetime import datetime
from typing import Optional
import uuid

from sqlmodel import SQLModel, Field


class InterviewSession(SQLModel, table=True):
    __tablename__ = "interview_sessions"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    application_id: Optional[int] = Field(default=None, foreign_key="applications.id")
    role: str = Field(max_length=100)
    company: Optional[str] = Field(default=None, max_length=100)
    # behavioral | technical | system_design | hr
    interview_type: str = Field(default="behavioral")
    # easy | medium | hard
    difficulty: str = Field(default="medium")
    # active | completed | abandoned
    status: str = Field(default="active")
    total_questions: int = Field(default=5)
    current_question_index: int = Field(default=0)
    overall_score: Optional[float] = Field(default=None)
    ai_feedback_summary: Optional[str] = Field(default=None)
    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = Field(default=None)


class InterviewTurn(SQLModel, table=True):
    __tablename__ = "interview_turns"

    id: Optional[int] = Field(default=None, primary_key=True)
    session_id: int = Field(foreign_key="interview_sessions.id", index=True)
    question_index: int
    question: str
    # ai_generated | web | your_docs
    question_source: str = Field(default="ai_generated")
    source_url: Optional[str] = Field(default=None)
    user_answer: Optional[str] = Field(default=None)
    ai_feedback: Optional[str] = Field(default=None)
    score: Optional[float] = Field(default=None)
    strengths: Optional[str] = Field(default=None)
    improvements: Optional[str] = Field(default=None)
    answered_at: Optional[datetime] = Field(default=None)
