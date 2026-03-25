"""
Specialist sub-agents — each wraps a focused ReAct graph as a LangChain tool.

Architecture (agent-as-tool pattern):
  Orchestrator (GPT-4.1)
    ├── job_search_agent      → sub-ReAct (GPT-4.1-mini + LinkedIn/Tavily)
    ├── prep_coach_agent      → sub-ReAct (Claude Sonnet + docs/web)
    └── application_manager   → sub-ReAct (GPT-4.1-mini + docs/web/Gmail)

Each specialist receives a natural-language query and returns a string result
that the orchestrator synthesises into the final response.
"""
from __future__ import annotations

import logging

from langchain_core.messages import HumanMessage
from langchain_core.tools import BaseTool, tool
from langgraph.prebuilt import create_react_agent

from app.services.llm import get_llm, get_planner_llm

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Shared tool helpers
# ---------------------------------------------------------------------------

def _make_web_search_tool():
    """Return Tavily tool if configured, else None."""
    from app.core.config import get_settings  # noqa: PLC0415
    settings = get_settings()
    if not settings.TAVILY_API_KEY:
        return None
    from langchain_community.tools.tavily_search import TavilySearchResults  # noqa: PLC0415
    return TavilySearchResults(
        name="web_search",
        description="Search the web for job market info, company details, salary data, interview tips.",
        max_results=5,
        tavily_api_key=settings.TAVILY_API_KEY,
    )


def _get_linkedin_tools() -> list[BaseTool]:
    from app.services.mcp_tools import get_server_tools  # noqa: PLC0415
    return get_server_tools("linkedin")


def _get_gmail_tools() -> list[BaseTool]:
    from app.services.mcp_tools import get_server_tools  # noqa: PLC0415
    return get_server_tools("gmail")


async def _run_sub_agent(graph, query: str) -> str:
    """Invoke a compiled sub-agent graph and return its last message."""
    result = await graph.ainvoke({"messages": [HumanMessage(content=query)]})
    return result["messages"][-1].content


# ---------------------------------------------------------------------------
# Specialist factory — builds tools closed over user_id
# ---------------------------------------------------------------------------

def build_specialist_tools(user_id: str) -> list[BaseTool]:
    """
    Returns specialist agent tools scoped to user_id.
    Called once per request inside build_tools().
    """
    from app.services.rag import search as rag_search  # noqa: PLC0415

    # ------------------------------------------------------------------ #
    #  Job Search Agent                                                    #
    #  LLM: executor (fast) | Tools: LinkedIn MCP + web_search            #
    # ------------------------------------------------------------------ #
    def _build_job_search_graph():
        job_tools: list = []
        web = _make_web_search_tool()
        if web:
            job_tools.append(web)

        # LinkedIn MCP tools as secondary option (prone to CAPTCHA/rate-limits)
        job_tools.extend(_get_linkedin_tools())

        if not job_tools:
            return None  # no tools available — skip this specialist

        system = (
            "You are a job search specialist. Your goal is to return REAL, currently open job postings "
            "with actual apply links — never generate fictional or generic listings.\n\n"
            "**Search strategy:**\n"
            "1. Use web_search with a query like: "
            "   'site:linkedin.com/jobs <role> <location> -closed -expired'\n"
            "   This returns real LinkedIn job URLs directly.\n"
            "2. Also try: 'site:linkedin.com/jobs/view <role> <location>'\n"
            "3. If LinkedIn MCP tools (search_jobs) are available and not rate-limited, use them too.\n\n"
            "Return results as a numbered list. For EACH job include:\n"
            "- **Job Title** at **Company Name**\n"
            "- Location (remote / hybrid / onsite + city)\n"
            "- Eligibility & Requirements (years of experience, must-have skills, education)\n"
            "- **Apply Link**: the full LinkedIn job URL from the search result\n"
            "- One-line note on why this role matches the query\n\n"
            "Aim for 5–10 real job listings. Do not produce market summaries or generic advice."
        )
        return create_react_agent(get_llm(), job_tools, prompt=system)

    @tool
    async def job_search_agent(query: str) -> str:
        """
        Specialist agent for job hunting tasks.

        Use for:
        - Searching for open job roles matching target role/skills
        - Researching a specific company (culture, tech stack, recent news)
        - Comparing multiple job descriptions
        - Finding salary ranges for a role/location
        - Looking up a recruiter or hiring manager on LinkedIn

        Args:
            query: Detailed description of what to search for.
        """
        graph = _build_job_search_graph()
        if graph is None:
            return "Job search is unavailable right now. Please try again later."
        try:
            return await _run_sub_agent(graph, query)
        except Exception as exc:
            logger.warning("job_search_agent error: %s", exc)
            return "Something went wrong during job search. Please try again."

    # ------------------------------------------------------------------ #
    #  Prep Coach Agent                                                    #
    #  LLM: planner (Claude Sonnet — deep reasoning)                       #
    #  Tools: search_documents + web_search                               #
    # ------------------------------------------------------------------ #
    def _make_search_docs_tool():
        @tool
        def search_documents(query: str) -> str:
            """Search the user's uploaded documents (resume, JDs, notes, feedback)."""
            results = rag_search(query=query, user_id=user_id, top_k=5)
            if not results:
                return "No relevant documents found."
            return "\n\n---\n\n".join(
                f"[{r['doc_type'].upper()} — {r['filename']}]\n{r['text']}"
                for r in results
            )
        return search_documents

    def _build_prep_coach_graph():
        prep_tools: list = [_make_search_docs_tool()]
        web = _make_web_search_tool()
        if web:
            prep_tools.append(web)
        system = (
            "You are an elite interview preparation coach specialising in software engineering and tech leadership roles.\n\n"
            "You have access to the user's uploaded resume, job descriptions, interview feedback, and notes. "
            "Always search these documents before answering — your advice must be grounded in the user's actual background.\n\n"
            "**Gap analysis**: Compare the user's skills and experience directly against the JD. "
            "List each requirement, rate how well the user meets it (strong/partial/gap), "
            "and explain the delta with specific evidence from their documents.\n\n"
            "**Mock questions**: Generate questions that reflect this exact JD and company. "
            "For each question, provide: the question, what the interviewer is really testing, "
            "and a strong answer framework tailored to the user's background.\n\n"
            "**Study plans**: Break prep into weekly milestones. Specify topics, resources (books, courses, LeetCode tags), "
            "and daily time estimates. Prioritise by impact on this specific role.\n\n"
            "**Resume feedback**: Point to specific lines that are weak and rewrite them. "
            "Flag missing keywords from the JD. Suggest quantifiable achievements to add.\n\n"
            "Be direct and specific. Every recommendation should reference the user's actual situation — "
            "never give generic interview tips."
        )
        return create_react_agent(get_planner_llm(), prep_tools, prompt=system)

    @tool
    async def prep_coach_agent(query: str) -> str:
        """
        Specialist agent for deep interview preparation and skill gap analysis.

        Use for:
        - Analysing skill gaps vs a specific job description
        - Generating mock interview questions (technical + behavioural)
        - Building a targeted study/prep plan for a role
        - Reviewing and suggesting improvements to the user's resume
        - Comparing the user's background against what a JD requires

        Args:
            query: What preparation help is needed (be specific about role/company if known).
        """
        graph = _build_prep_coach_graph()
        try:
            return await _run_sub_agent(graph, query)
        except Exception as exc:
            logger.warning("prep_coach_agent error: %s", exc)
            return "Something went wrong during prep coaching. Please try again."

    # ------------------------------------------------------------------ #
    #  Application Manager Agent                                           #
    #  LLM: executor (fast) | Tools: docs + web + Gmail                   #
    # ------------------------------------------------------------------ #
    def _build_application_manager_graph():
        app_tools: list = [_make_search_docs_tool()]
        web = _make_web_search_tool()
        if web:
            app_tools.append(web)
        # All Gmail MCP tools (list_emails, get_email, send_email, search_emails, etc.)
        app_tools.extend(_get_gmail_tools())

        system = (
            "You are an application tracking and recruiter communication specialist.\n\n"
            "Your goals: keep the user's pipeline moving, surface stalled applications, "
            "and help them communicate professionally with recruiters.\n\n"
            "**Application status**: Summarise where each application stands, flag any that have gone cold "
            "(no response in 7+ days after an active stage), and recommend action for each.\n\n"
            "**Follow-up emails**: Draft concise, personalised follow-ups. "
            "Reference the specific role, company, and last interaction. "
            "Tone: confident and professional, not desperate. "
            "Always show the draft and ask for approval before sending.\n\n"
            "**Gmail scan**: When checking for recruiter responses, search for emails from the company domain, "
            "common recruiter phrases, and calendar invites. Summarise what you find — don't just list raw emails.\n\n"
            "**Next steps**: For each active application, state the recommended next action and timing "
            "(e.g. 'Follow up with Jane at Stripe — it's been 9 days since the technical screen').\n\n"
            "Be proactive: if you see a pattern (e.g. many rejections at the same stage), call it out."
        )
        return create_react_agent(get_llm(), app_tools, prompt=system)

    @tool
    async def application_manager_agent(query: str) -> str:
        """
        Specialist agent for managing job applications and recruiter communications.

        Use for:
        - Checking the status of a specific application or company
        - Drafting follow-up emails to recruiters
        - Finding recruiter contact information
        - Suggesting next steps for a stalled application
        - Summarising recent recruiter correspondence from Gmail
        - Researching whether to follow up or move on

        Args:
            query: What application management task is needed.
        """
        graph = _build_application_manager_graph()
        try:
            return await _run_sub_agent(graph, query)
        except Exception as exc:
            logger.warning("application_manager_agent error: %s", exc)
            return "Something went wrong while managing your applications. Please try again."

    return [job_search_agent, prep_coach_agent, application_manager_agent]
