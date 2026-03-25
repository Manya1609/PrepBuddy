# PrepPilot

AI-powered job prep coach — manage your job search, track skills and goals, practice for interviews, and stay accountable with a prep partner.

---

## What It Does

- **AI Chat** — conversational coach grounded in your resume, skills, and open goals
- **Job Applications** — track your pipeline; search live job postings via Tavily
- **Daily & Weekly Goals** — AI-suggested goals broken down into daily tasks
- **Skills Tracker** — track skill levels, get role-specific suggestions, log practice
- **Interview Practice** — generate company- and role-specific questions from your docs + web
- **Document RAG** — upload resume, JDs, feedback; AI searches them to ground every answer
- **Accountability Partner** — link with a partner to share notes, goals, and progress
- **Notes** — private or shared notes, linkable to specific applications

---

## Architecture

```
Streamlit UI  ──►  FastAPI backend  ──►  LangGraph Agent
                        │                    ├── RAG (Qdrant)
                        │                    ├── Web search (Tavily)
                        │                    ├── job_search_agent  (sub-agent)
                        │                    ├── prep_coach_agent  (sub-agent)
                        │                    └── application_manager_agent (sub-agent)
                        │
                        ├── PostgreSQL (SQLModel ORM)
                        └── Qdrant (vector search)
```

The orchestrator is a LangGraph ReAct agent (GPT-4.1) rebuilt fresh per request so its system prompt embeds live user context. It delegates to three specialist sub-agents via the **agent-as-tool** pattern:

| Agent | LLM | Tools |
|---|---|---|
| Orchestrator | GPT-4.1 | RAG search, Tavily, goal suggester |
| `job_search_agent` | GPT-4.1-mini | Tavily (`site:linkedin.com/jobs`), LinkedIn MCP (optional) |
| `prep_coach_agent` | Claude Sonnet | RAG search, Tavily |
| `application_manager_agent` | GPT-4.1-mini | RAG search, Tavily, Gmail MCP (optional) |

LLM routing in `app/services/llm.py`:
- `"openai:<model>"` → Azure APIM proxy (needs `APIM_BASE_URL` + `APIM_SUBSCRIPTION_KEY`)
- `"anthropic:<model>"` → AWS Bedrock (needs AWS creds + `BEDROCK_REGION`)
- Anything else → `init_chat_model` passthrough

---

## Quick Start

**Prerequisites:** Python 3.13+, [uv](https://docs.astral.sh/uv/), Docker

```bash
git clone https://github.com/Prathamisok/PrepPilot
cd PrepPilot
uv sync
```

Create `.env` (minimum required):

```env
POSTGRES_USER=myuser
POSTGRES_PASSWORD=supersecret
POSTGRES_DB=mydatabase
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
QDRANT_HOST=localhost
QDRANT_PORT=6333
JWT_SECRET=change-me-in-production
APIM_BASE_URL=https://your-apim.azure-api.net
APIM_SUBSCRIPTION_KEY=your-key
TAVILY_API_KEY=tvly-...   # optional but recommended
```

```bash
docker compose up -d                           # start Postgres + Qdrant + Adminer (port 8080)
uv run alembic upgrade head                    # run DB migrations
uv run uvicorn app.main:app --reload           # backend  → http://localhost:8000/docs
uv run streamlit run streamlit_app/app.py      # frontend → http://localhost:8501
uv run pytest                                  # run tests (requires Docker running)
```

---

## Configuration

| Variable | Default | Description |
|---|---|---|
| `LLM_MODEL` | `openai:gpt-4.1-mini` | Specialist / fast LLM |
| `LLM_MODEL_ORCHESTRATOR` | `openai:gpt-4.1` | Main chat agent |
| `LLM_MODEL_PLANNER` | `openai:gpt-4.1` | Deep reasoning (Claude Sonnet recommended) |
| `EMBEDDING_PROVIDER` | `local` | `local` (sentence-transformers, no creds) or `bedrock` (Cohere) |
| `TAVILY_API_KEY` | — | Web search — enables job search and interview prep |
| `LINKEDIN_MCP_ENABLED` | `false` | LinkedIn MCP scraper (Tavily is the recommended alternative) |
| `GMAIL_MCP_ENABLED` | `false` | Gmail MCP for recruiter email scanning |
| `CHAT_HISTORY_LIMIT` | `20` | Max messages passed to agent per request |

---

## Optional Integrations

**AWS Bedrock** (Claude Sonnet + Cohere embeddings):
```env
EMBEDDING_PROVIDER=bedrock
LLM_MODEL_PLANNER=anthropic:claude-sonnet-4-6
BEDROCK_REGION=us-east-1
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
```

**LinkedIn MCP** (browser-based; prone to rate limits — Tavily is the stable alternative):
```bash
uvx linkedin-scraper-mcp --login   # one-time browser login
# then set LINKEDIN_MCP_ENABLED=true in .env
```

**Gmail MCP** (scans recruiter emails, drafts follow-ups; requires Node.js/npx):
```bash
# set GMAIL_MCP_ENABLED=true — first run opens OAuth browser flow automatically
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Streamlit |
| Backend | FastAPI + Uvicorn |
| Agent Framework | LangGraph + LangChain |
| LLMs | GPT-4.1 (Azure APIM), Claude Sonnet (AWS Bedrock) |
| Vector DB | Qdrant |
| Relational DB | PostgreSQL 16 + SQLModel (async SQLAlchemy) |
| Auth | JWT (python-jose) + bcrypt |
| Migrations | Alembic |
| Web Search | Tavily |
| MCP | langchain-mcp-adapters (LinkedIn, Gmail) |
