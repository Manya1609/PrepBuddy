"""
Text chunking service.

All parameters are driven by Settings so they can be tuned via .env:
  CHUNK_SIZE        — max characters per chunk           (default 512)
  CHUNK_OVERLAP     — overlap between chunks in chars    (default 64)
  CHUNK_SEPARATORS  — comma-separated list tried in order (default "\\n\\n,\\n, ")

Uses LangChain's RecursiveCharacterTextSplitter under the hood (battle-tested,
handles edge cases like long words with no whitespace gracefully).
"""
from __future__ import annotations

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import get_settings

settings = get_settings()


def _parse_separators(raw: str) -> list[str]:
    """
    CHUNK_SEPARATORS is stored as a comma-joined string so it survives .env.
    E.g.  "\\n\\n,\\n, "  →  ["\\n\\n", "\\n", " "]
    """
    return [s.replace("\\n", "\n").replace("\\t", "\t") for s in raw.split(",")]


def get_splitter(
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
    separators: list[str] | None = None,
) -> RecursiveCharacterTextSplitter:
    """
    Returns a configured splitter.  Pass overrides to tune per-call;
    defaults come from Settings (env vars).
    """
    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size or settings.CHUNK_SIZE,
        chunk_overlap=chunk_overlap or settings.CHUNK_OVERLAP,
        separators=separators or _parse_separators(settings.CHUNK_SEPARATORS),
        length_function=len,
        is_separator_regex=False,
    )


def chunk_text(
    text: str,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
    separators: list[str] | None = None,
) -> list[str]:
    """
    Split *text* into overlapping chunks.

    Returns a list of strings.  Empty/whitespace-only text returns [].
    """
    text = text.strip()
    if not text:
        return []
    splitter = get_splitter(chunk_size, chunk_overlap, separators)
    return splitter.split_text(text)
