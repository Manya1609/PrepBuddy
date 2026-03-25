from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Literal


class Settings(BaseSettings):
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    POSTGRES_HOST: str
    POSTGRES_PORT: int

    QDRANT_HOST: str
    QDRANT_PORT: int

    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRY_HOURS: int = 72

    # --- Embedding ---
    # "local"   → sentence-transformers (runs on CPU, no API key needed)
    # "bedrock" → AWS Bedrock Cohere embed-english-v3 (needs AWS creds)
    EMBEDDING_PROVIDER: Literal["local", "bedrock"] = "local"

    # local: any sentence-transformers model name (MTEB leaderboard)
    # bedrock: cohere model ID on Bedrock
    LOCAL_EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"          # 384-dim
    BEDROCK_EMBEDDING_MODEL: str = "cohere.embed-english-v3"        # 1024-dim
    BEDROCK_REGION: str = "us-east-1"

    # --- Chunking (all tunable) ---
    CHUNK_SIZE: int = 512           # characters per chunk
    CHUNK_OVERLAP: int = 64         # overlap between consecutive chunks
    CHUNK_SEPARATORS: str = "\n\n,\n, "  # comma-separated list, tried in order

    # --- Retrieval ---
    SEARCH_TOP_K: int = 5           # default number of results returned

    # --- LLM routing ---
    # Model string format drives routing in app/services/llm.py:
    #   "openai:<model>"     → APIM proxy (needs APIM_BASE_URL + APIM_SUBSCRIPTION_KEY)
    #   "anthropic:<model>"  → AWS Bedrock (needs AWS creds, BEDROCK_REGION)
    #   anything else        → passed straight to init_chat_model
    LLM_MODEL: str = "openai:gpt-4.1-mini"
    LLM_TEMPERATURE: float = 0.3

    # APIM (Azure API Management) proxy — used for OpenAI-routed models
    APIM_BASE_URL: str = ""
    APIM_SUBSCRIPTION_KEY: str = ""

    # Max conversation messages to pass into agent context
    CHAT_HISTORY_LIMIT: int = 20

    # Orchestrator LLM — main chat agent; higher quality reasoning than the mini model
    LLM_MODEL_ORCHESTRATOR: str = "openai:gpt-4.1"

    # Planner LLM — used for deep reasoning (e.g. goal suggestions, prep coaching via Claude Sonnet)
    # Requires AWS credentials for Bedrock. Set to "openai:gpt-4.1" for APIM proxy.
    LLM_MODEL_PLANNER: str = "openai:gpt-4.1"

    # --- External tools ---
    # Tavily web search — get a free API key at https://tavily.com
    TAVILY_API_KEY: str = ""

    # LinkedIn MCP — set True after one-time browser login:
    #   uvx linkedin-scraper-mcp --login
    LINKEDIN_MCP_ENABLED: bool = False
    LINKEDIN_EMAIL: str = ""
    LINKEDIN_PASSWORD: str = ""

    # Gmail MCP — set True after OAuth setup (requires Node.js / npx):
    #   First run will open a browser OAuth consent screen automatically.
    GMAIL_MCP_ENABLED: bool = False

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache
def get_settings():
    return Settings()
