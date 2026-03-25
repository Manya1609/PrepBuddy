"""
LangChain tools available to the orchestrator agent.

Orchestrator direct tools (always available):
  search_documents  — RAG over user's docs via Qdrant
  suggest_goals     — Sonnet planner for daily/weekly goal suggestions
  web_search        — Tavily web search (if TAVILY_API_KEY set)

Specialist sub-agents (agent-as-tool pattern):
  job_search_agent         — GPT-4.1-mini + LinkedIn/Tavily
  prep_coach_agent         — Claude Sonnet + docs/web (deep preparation)
  application_manager_agent — GPT-4.1-mini + docs/Gmail

MCP raw tools NOT added directly to orchestrator — specialists expose them
with focused prompts. This keeps the orchestrator's tool list lean.
"""
from __future__ import annotations

from langchain_core.tools import tool

from app.services import rag


def build_tools(
    user_id: str,
    user_context: str = "",
    user_name: str = "",
    target_role: str | None = None,
) -> list:
    """
    Returns a list of LangChain tools scoped to *user_id*.
    Extra context args are closed over by the suggest_goals tool.
    """

    @tool
    def search_documents(query: str) -> str:
        """
        Search the user's uploaded documents (resume, job descriptions, notes,
        interview feedback) using semantic similarity.

        Use this whenever the user asks anything that might be answered by
        their own documents — e.g. "What skills are in my resume?",
        "What does the JD require?", "Summarise my interview notes".

        Args:
            query: Natural language search query.

        Returns:
            Relevant text excerpts from the user's documents, or a message
            saying nothing was found.
        """
        results = rag.search(query=query, user_id=user_id, top_k=5)
        if not results:
            return "No relevant documents found for that query."
        parts = []
        for r in results:
            parts.append(
                f"[{r['doc_type'].upper()} — {r['filename']} | chunk {r['chunk_index']} | score {r['score']}]\n{r['text']}"
            )
        return "\n\n---\n\n".join(parts)

    @tool
    def suggest_goals(focus_area: str = "") -> str:
        """
        Ask the AI planner (Claude Sonnet via Bedrock) to suggest specific,
        actionable goals for today based on the user's skills, open goals,
        and recent activity.

        Use this when the user asks for goal suggestions, wants to know what
        to focus on today, or asks what they should work on.

        Args:
            focus_area: Optional topic to focus on
                        (e.g. "system design", "resume", "coding").

        Returns:
            A formatted list of suggested goals with reasons.
        """
        from app.agents.goal_suggester import suggest_goals as _suggest  # noqa: PLC0415

        suggestions = _suggest(
            user_context=user_context,
            user_name=user_name,
            target_role=target_role,
            focus_area=focus_area,
        )
        if not suggestions:
            return "Could not generate goal suggestions at this time."

        parts = []
        priority_tags = {"high": "[HIGH]", "med": "[MED]", "low": "[LOW]"}
        for i, g in enumerate(suggestions, 1):
            tag = priority_tags.get(g.get("priority", "med"), "[MED]")
            parts.append(
                f"{i}. {tag} {g['description']}\n"
                f"   Category: {g.get('category', 'general')}\n"
                f"   Why: {g.get('reason', '')}"
            )
        return "\n\n".join(parts)

    tools: list = [search_documents, suggest_goals]

    # --- Tavily web search (direct, for quick lookups) ---
    from app.core.config import get_settings  # noqa: PLC0415
    settings = get_settings()
    if settings.TAVILY_API_KEY:
        from langchain_community.tools.tavily_search import TavilySearchResults  # noqa: PLC0415
        tools.append(
            TavilySearchResults(
                name="web_search",
                description=(
                    "Quick web search for facts, company info, salary data, interview tips. "
                    "For deep job search or prep tasks, prefer the specialist agents below."
                ),
                max_results=5,
                tavily_api_key=settings.TAVILY_API_KEY,
            )
        )

    # --- Specialist sub-agents (focused LLM+tool pipelines) ---
    from app.agents.specialists import build_specialist_tools  # noqa: PLC0415
    tools.extend(build_specialist_tools(user_id))

    return tools
