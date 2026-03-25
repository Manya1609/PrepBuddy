"""
LLM factory using the routing wrapper.

Model string format:
  "openai:<model>"     → APIM proxy  (OpenAI-compatible, needs APIM_BASE_URL + APIM_SUBSCRIPTION_KEY)
  "anthropic:<model>"  → AWS Bedrock (remapped to bedrock:us.anthropic.<model>)
  anything else        → passed straight to init_chat_model (e.g. "openai:gpt-4o")

Usage:
    from app.services.llm import get_llm, get_orchestrator_llm, get_planner_llm
    llm = get_llm()               # GPT-4.1-mini — fast, tool-heavy specialists
    llm = get_orchestrator_llm()  # GPT-4.1 — main chat orchestrator, richer reasoning
    llm = get_planner_llm()       # Claude Sonnet — deep reasoning, goal/prep coaching
"""
from __future__ import annotations

from functools import lru_cache

from langchain.chat_models import init_chat_model

from app.core.config import get_settings


def init_routed_chat_model(*, model: str, temperature: float = 0.0, **kwargs):
    """
    Route LLM calls based on model prefix.

    - openai:<model>    → APIM proxy (base_url + subscription key header)
    - anthropic:<model> → AWS Bedrock (remapped to bedrock:us.anthropic.<model>)
    - <anything else>   → init_chat_model passthrough
    """
    if model.startswith("openai:"):
        # Use get_settings() so pydantic-settings .env values are read correctly
        settings = get_settings()
        kwargs.setdefault("base_url", settings.APIM_BASE_URL)
        kwargs.setdefault("api_key", "DUMMY")
        kwargs.setdefault("default_headers", {"Ocp-Apim-Subscription-Key": settings.APIM_SUBSCRIPTION_KEY})
        return init_chat_model(model=model, temperature=temperature, **kwargs)

    if model.startswith("anthropic:"):
        kwargs.setdefault("region_name", "us-east-1")
        model = model.replace("anthropic:", "bedrock:us.anthropic.")
        return init_chat_model(model=model, temperature=temperature, **kwargs)

    return init_chat_model(model=model, temperature=temperature, **kwargs)


@lru_cache(maxsize=1)
def get_llm():
    """Return the executor LLM (GPT-4.1-mini via APIM) — fast chat + tool use."""
    settings = get_settings()
    return init_routed_chat_model(
        model=settings.LLM_MODEL,
        temperature=settings.LLM_TEMPERATURE,
    )


@lru_cache(maxsize=1)
def get_orchestrator_llm():
    """Return the orchestrator LLM (GPT-4.1 via APIM) — main chat agent, richer reasoning."""
    settings = get_settings()
    return init_routed_chat_model(
        model=settings.LLM_MODEL_ORCHESTRATOR,
        temperature=0.4,   # slightly expressive for planner persona
    )


@lru_cache(maxsize=1)
def get_planner_llm():
    """Return the planner LLM (Claude Sonnet via Bedrock) — deep reasoning, goal/prep coaching."""
    settings = get_settings()
    return init_routed_chat_model(
        model=settings.LLM_MODEL_PLANNER,
        temperature=0.5,   # slight creativity for goal generation
    )
