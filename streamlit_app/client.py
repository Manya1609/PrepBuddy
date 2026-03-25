"""
Thin HTTP client wrapping the FastAPI backend.
All methods raise on HTTP errors so callers can handle them cleanly.
"""
from __future__ import annotations

import httpx
from typing import Any

API_BASE = "http://localhost:8000"


class APIError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"HTTP {status_code}: {detail}")


def _raise_for(resp: httpx.Response):
    if not resp.is_success:
        try:
            detail = resp.json().get("detail", resp.text)
        except Exception:
            detail = resp.text
        raise APIError(resp.status_code, detail)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def login(email: str, password: str) -> str:
    """Returns JWT access token."""
    resp = httpx.post(f"{API_BASE}/auth/login", json={"email": email, "password": password})
    _raise_for(resp)
    return resp.json()["access_token"]


def signup(name: str, email: str, password: str, target_role: str = "") -> str:
    """Sign up and return JWT access token."""
    payload: dict[str, Any] = {"name": name, "email": email, "password": password}
    if target_role:
        payload["target_role"] = target_role
    resp = httpx.post(f"{API_BASE}/auth/signup", json=payload)
    _raise_for(resp)
    return resp.json()["access_token"]


def get_me(token: str) -> dict:
    resp = httpx.get(f"{API_BASE}/auth/me", headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def update_profile(
    token: str,
    target_role: str | None = None,
    current_role: str | None = None,
    experience_level: str | None = None,
    name: str | None = None,
) -> dict:
    payload: dict[str, Any] = {}
    if target_role is not None:
        payload["target_role"] = target_role
    if current_role is not None:
        payload["current_role"] = current_role
    if experience_level is not None:
        payload["experience_level"] = experience_level
    if name is not None:
        payload["name"] = name
    resp = httpx.patch(f"{API_BASE}/auth/me", json=payload, headers=_auth(token))
    _raise_for(resp)
    return resp.json()


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------

def chat(message: str, token: str, session_id: str | None = None, session_type: str = "private") -> dict:
    """
    Non-streaming chat. Returns {"reply": str, "session_id": str}.
    Kept as fallback — prefer chat_stream() for interactive use.
    """
    payload: dict[str, Any] = {"message": message, "session_type": session_type}
    if session_id:
        payload["session_id"] = session_id
    resp = httpx.post(
        f"{API_BASE}/api/chat",
        json=payload,
        headers=_auth(token),
        timeout=120.0,
    )
    _raise_for(resp)
    return resp.json()


def chat_stream(
    message: str,
    token: str,
    session_id: str | None = None,
    session_type: str = "private",
):
    """
    Streaming chat — generator that yields (event_type, data) tuples.

    Event types:
      "token"   → data is a string token chunk
      "done"    → data is {"session_id": str, "full_reply": str}
      "error"   → data is an error string
    """
    import json as _json  # noqa: PLC0415

    payload: dict[str, Any] = {"message": message, "session_type": session_type}
    if session_id:
        payload["session_id"] = session_id

    with httpx.stream(
        "POST",
        f"{API_BASE}/api/chat/stream",
        json=payload,
        headers=_auth(token),
        timeout=180.0,
    ) as resp:
        if not resp.is_success:
            resp.read()
            _raise_for(resp)

        buffer = ""
        for raw in resp.iter_text():
            buffer += raw
            # SSE messages are separated by \n\n
            while "\n\n" in buffer:
                event_str, buffer = buffer.split("\n\n", 1)
                for line in event_str.splitlines():
                    if line.startswith("data: "):
                        try:
                            data = _json.loads(line[6:])
                        except _json.JSONDecodeError:
                            continue
                        if "error" in data:
                            yield "error", data["error"]
                        elif data.get("done"):
                            yield "done", data
                        elif "token" in data:
                            yield "token", data["token"]


def get_sessions(token: str) -> list[dict]:
    resp = httpx.get(f"{API_BASE}/api/chat/sessions", headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def get_history(session_id: str, token: str) -> list[dict]:
    resp = httpx.get(f"{API_BASE}/api/chat/history/{session_id}", headers=_auth(token))
    _raise_for(resp)
    return resp.json()


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------

def upload_document(file_bytes: bytes, filename: str, doc_type: str, token: str) -> dict:
    resp = httpx.post(
        f"{API_BASE}/api/documents/upload",
        headers=_auth(token),
        data={"doc_type": doc_type},
        files={"file": (filename, file_bytes, "text/plain")},
        timeout=60.0,
    )
    _raise_for(resp)
    return resp.json()


def get_documents(token: str) -> list[dict]:
    resp = httpx.get(f"{API_BASE}/api/documents", headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def delete_document(doc_id: str, token: str) -> None:
    resp = httpx.delete(f"{API_BASE}/api/documents/{doc_id}", headers=_auth(token))
    _raise_for(resp)


# ---------------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------------

def get_skills(token: str) -> list[dict]:
    resp = httpx.get(f"{API_BASE}/api/skills", headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def create_skill(
    skill_name: str, current_level: int, target_level: int, token: str,
    category: str | None = None, required_for_role: bool = False,
) -> dict:
    payload: dict[str, Any] = {
        "skill_name": skill_name, "current_level": current_level,
        "target_level": target_level, "required_for_role": required_for_role,
    }
    if category:
        payload["category"] = category
    resp = httpx.post(f"{API_BASE}/api/skills", json=payload, headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def bulk_create_skills(skills: list[dict], token: str) -> list[dict]:
    """Create multiple skills at once. Each dict should have SkillCreate fields."""
    resp = httpx.post(f"{API_BASE}/api/skills/bulk", json=skills, headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def suggest_skills(token: str) -> list[dict]:
    """Ask LLM to suggest skills for the user's target role."""
    resp = httpx.get(
        f"{API_BASE}/api/skills/suggest",
        headers=_auth(token),
        timeout=60.0,
    )
    _raise_for(resp)
    return resp.json()


def update_skill(skill_id: int, token: str, **fields) -> dict:
    resp = httpx.patch(
        f"{API_BASE}/api/skills/{skill_id}",
        json=fields,
        headers=_auth(token),
    )
    _raise_for(resp)
    return resp.json()


def mark_skill_practiced(skill_id: int, token: str) -> dict:
    resp = httpx.post(f"{API_BASE}/api/skills/{skill_id}/practiced", headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def delete_skill(skill_id: int, token: str) -> None:
    resp = httpx.delete(f"{API_BASE}/api/skills/{skill_id}", headers=_auth(token))
    _raise_for(resp)


# ---------------------------------------------------------------------------
# Goals
# ---------------------------------------------------------------------------

def get_goals(token: str, date: str | None = None, status: str | None = None) -> list[dict]:
    params: dict = {}
    if date:
        params["date"] = date
    if status:
        params["status"] = status
    resp = httpx.get(f"{API_BASE}/api/goals", params=params, headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def create_goal(
    date: str,
    description: str,
    token: str,
    category: str | None = None,
    priority: str = "med",
    source: str = "self",
    reason: str | None = None,
) -> dict:
    payload: dict = {
        "date": date,
        "description": description,
        "priority": priority,
        "source": source,
    }
    if category:
        payload["category"] = category
    if reason:
        payload["reason"] = reason
    resp = httpx.post(f"{API_BASE}/api/goals", json=payload, headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def update_goal(goal_id: int, status: str, token: str) -> dict:
    resp = httpx.patch(
        f"{API_BASE}/api/goals/{goal_id}",
        json={"status": status},
        headers=_auth(token),
    )
    _raise_for(resp)
    return resp.json()


def suggest_goals(token: str, focus_area: str = "") -> list[dict]:
    params: dict = {}
    if focus_area:
        params["focus_area"] = focus_area
    resp = httpx.post(
        f"{API_BASE}/api/goals/suggest",
        params=params,
        headers=_auth(token),
        timeout=90.0,  # Bedrock calls can be slow
    )
    _raise_for(resp)
    return resp.json()


# ---------------------------------------------------------------------------
# Weekly Goals
# ---------------------------------------------------------------------------

def get_weekly_goals(token: str, week_start: str | None = None) -> list[dict]:
    params: dict = {}
    if week_start:
        params["week_start"] = week_start
    resp = httpx.get(f"{API_BASE}/api/weekly-goals", params=params, headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def create_weekly_goal(
    week_start: str, title: str, token: str,
    description: str | None = None, category: str | None = None, priority: str = "med",
) -> dict:
    payload: dict = {"week_start": week_start, "title": title, "priority": priority}
    if description:
        payload["description"] = description
    if category:
        payload["category"] = category
    resp = httpx.post(f"{API_BASE}/api/weekly-goals", json=payload, headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def update_weekly_goal(wg_id: int, token: str, **fields) -> dict:
    resp = httpx.patch(f"{API_BASE}/api/weekly-goals/{wg_id}", json=fields, headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def suggest_daily_from_weekly(wg_id: int, token: str) -> list[dict]:
    """Ask LLM to break a weekly goal into daily sub-tasks."""
    resp = httpx.post(
        f"{API_BASE}/api/weekly-goals/{wg_id}/suggest-daily",
        headers=_auth(token),
        timeout=90.0,
    )
    _raise_for(resp)
    return resp.json()


def delete_weekly_goal(wg_id: int, token: str) -> None:
    resp = httpx.delete(f"{API_BASE}/api/weekly-goals/{wg_id}", headers=_auth(token))
    _raise_for(resp)


# ---------------------------------------------------------------------------
# Notes
# ---------------------------------------------------------------------------

def get_notes(token: str, visibility: str | None = None, application_id: int | None = None) -> list[dict]:
    params: dict = {}
    if visibility:
        params["visibility"] = visibility
    if application_id:
        params["application_id"] = application_id
    resp = httpx.get(f"{API_BASE}/api/notes", params=params, headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def create_note(title: str, content: str, token: str, visibility: str = "private", application_id: int | None = None) -> dict:
    payload: dict = {"title": title, "content": content, "visibility": visibility}
    if application_id:
        payload["application_id"] = application_id
    resp = httpx.post(f"{API_BASE}/api/notes", json=payload, headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def update_note(note_id: int, token: str, **fields) -> dict:
    resp = httpx.patch(f"{API_BASE}/api/notes/{note_id}", json=fields, headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def delete_note(note_id: int, token: str) -> None:
    resp = httpx.delete(f"{API_BASE}/api/notes/{note_id}", headers=_auth(token))
    _raise_for(resp)


# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------

def get_applications(token: str) -> list[dict]:
    resp = httpx.get(f"{API_BASE}/api/applications", headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def create_application(
    company: str, role: str, date_applied: str, token: str,
    status: str = "applied", notes: str | None = None, job_url: str | None = None,
) -> dict:
    payload: dict = {"company": company, "role": role, "date_applied": date_applied, "status": status}
    if notes:
        payload["notes"] = notes
    if job_url:
        payload["job_url"] = job_url
    resp = httpx.post(f"{API_BASE}/api/applications", json=payload, headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def update_application(app_id: int, token: str, **fields) -> dict:
    resp = httpx.patch(f"{API_BASE}/api/applications/{app_id}", json=fields, headers=_auth(token))
    _raise_for(resp)
    return resp.json()


# ---------------------------------------------------------------------------
# Partners
# ---------------------------------------------------------------------------

def invite_partner(email: str, token: str) -> dict:
    resp = httpx.post(f"{API_BASE}/api/partners/invite", json={"email": email}, headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def get_partner_invites(token: str) -> list[dict]:
    resp = httpx.get(f"{API_BASE}/api/partners/invites", headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def accept_invite(invite_id: int, token: str) -> dict:
    resp = httpx.post(f"{API_BASE}/api/partners/accept/{invite_id}", headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def decline_invite(invite_id: int, token: str) -> None:
    resp = httpx.post(f"{API_BASE}/api/partners/decline/{invite_id}", headers=_auth(token))
    _raise_for(resp)


def get_my_partner(token: str) -> dict:
    resp = httpx.get(f"{API_BASE}/api/partners/me", headers=_auth(token))
    _raise_for(resp)
    return resp.json()


def unlink_partner(token: str) -> None:
    resp = httpx.delete(f"{API_BASE}/api/partners", headers=_auth(token))
    _raise_for(resp)


# ---------------------------------------------------------------------------
# Practice
# ---------------------------------------------------------------------------

def get_practice_questions(topic: str, token: str, company: str = "") -> dict:
    params: dict[str, Any] = {"topic": topic}
    if company:
        params["company"] = company
    resp = httpx.get(
        f"{API_BASE}/api/practice/questions",
        params=params,
        headers=_auth(token),
        timeout=60.0,
    )
    _raise_for(resp)
    return resp.json()


# ---------------------------------------------------------------------------
# Chat export
# ---------------------------------------------------------------------------

def export_chat(session_id: str, token: str) -> dict:
    resp = httpx.get(f"{API_BASE}/api/chat/export/{session_id}", headers=_auth(token))
    _raise_for(resp)
    return resp.json()


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
