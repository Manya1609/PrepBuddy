"""
Skill suggestion service — uses GPT-4.1 to recommend skills needed for the user's target role.

Given:
  - target_role: the role the user is preparing for
  - current_skills: list of skills already tracked (names + levels)

Returns a list of SkillSuggestion dicts: skill_name, category, target_level, reason.
Skills already tracked at target_level are excluded from suggestions.
"""
from __future__ import annotations

import json
import logging

from langchain_core.messages import HumanMessage, SystemMessage

from app.services.llm import get_orchestrator_llm

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a technical career coach with deep knowledge of hiring requirements across software engineering roles.

Your task: given a target job role and the candidate's current skill list, suggest the most important skills \
they still need to develop or are missing entirely. Focus on skills that are frequently tested in interviews \
or required on the job for this specific role.

Valid categories: technical, behavioral, domain
Target levels: 3 = intermediate, 4 = advanced, 5 = expert (recommend based on typical role requirements)

Respond ONLY with a valid JSON array. No markdown, no explanation — just the array.
Format:
[
  {
    "skill_name": "Exact skill name",
    "category": "technical|behavioral|domain",
    "target_level": 3 | 4 | 5,
    "reason": "One sentence: why this skill matters for this role and where the gap is"
  }
]

Rules:
- Return 5-10 suggestions sorted by impact (highest first)
- Do not suggest skills the user already has at or above target level
- Be specific: "Dynamic Programming" not "Algorithms", "System Design (Distributed)" not "Architecture"
"""


def suggest_skills(
    target_role: str,
    current_skills: list[dict],  # [{"skill_name": str, "current_level": int, "target_level": int}]
) -> list[dict]:
    """
    Suggest skills the user needs for their target role.
    Returns list of SkillSuggestion-compatible dicts. Returns [] on failure.
    """
    llm = get_orchestrator_llm()

    existing_summary = "\n".join(
        f"- {s['skill_name']}: level {s['current_level']}/{s['target_level']}"
        for s in current_skills
    ) or "None tracked yet."

    human = HumanMessage(content=f"""\
Target role: {target_role}

Current skills already tracked:
{existing_summary}

Suggest the most important missing or underdeveloped skills for this role.\
""")

    try:
        response = llm.invoke([SystemMessage(content=SYSTEM_PROMPT), human])
        content = response.content.strip()

        if "```" in content:
            for part in content.split("```"):
                part = part.strip()
                if part.startswith("json"):
                    part = part[4:].strip()
                if part.startswith("["):
                    content = part
                    break

        suggestions = json.loads(content)
        return suggestions if isinstance(suggestions, list) else []

    except Exception:
        logger.exception("Skill suggestion failed")
        return []
