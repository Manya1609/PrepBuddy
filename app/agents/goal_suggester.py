"""
Goal suggestion agent — uses the planner LLM (Claude Sonnet via Bedrock).

This is the "planner" in the multi-agent architecture:
- Analyzes user context (skills, goals, logs)
- Produces 3-5 specific, actionable goals for today
- Returns structured JSON list

Called by:
  - suggest_goals tool inside the main chat agent (executor LLM)
  - POST /api/goals/suggest REST endpoint
"""
from __future__ import annotations

import json
import logging
from datetime import date

from langchain_core.messages import HumanMessage, SystemMessage

from app.services.llm import get_planner_llm

logger = logging.getLogger(__name__)


def suggest_goals(
    user_context: str,
    user_name: str,
    target_role: str | None,
    focus_area: str = "",
    num_goals: int = 5,
) -> list[dict]:
    """
    Use the planner LLM (Claude Sonnet) to suggest goals for today.

    Returns a list of dicts with keys: description, category, priority, reason.
    Returns [] on failure (logs exception).
    """
    llm = get_planner_llm()
    today = date.today().isoformat()
    role_str = target_role or "their target role"
    focus_str = f"\nFocus area requested: {focus_area}" if focus_area else ""

    system = SystemMessage(content=f"""\
You are a career coaching AI helping {user_name} prepare for a {role_str} position.
Today is {today}.

Your task: Suggest {num_goals} specific, actionable goals for TODAY based on the user's context.
Each goal must be completable in a single day and directly relevant to interview/job preparation.

Valid categories: coding, system_design, resume, applications, networking, learning, interview_prep
Valid priorities: high, med, low

Respond ONLY with a valid JSON array — no markdown fences, no explanation, just the array.
Format:
[
  {{
    "description": "Concrete, specific action item",
    "category": "one of the valid categories",
    "priority": "high|med|low",
    "reason": "1-sentence explanation of why this matters now"
  }}
]""")

    human = HumanMessage(
        content=f"User context:\n{user_context}{focus_str}\n\nSuggest goals for today."
    )

    try:
        response = llm.invoke([system, human])
        content = response.content.strip()

        # Strip markdown code fences if the model wraps output anyway
        if "```" in content:
            for part in content.split("```"):
                part = part.strip()
                if part.startswith("json"):
                    part = part[4:].strip()
                if part.startswith("["):
                    content = part
                    break

        goals = json.loads(content)
        return goals if isinstance(goals, list) else []

    except Exception:
        logger.exception("Goal suggestion failed")
        return []
