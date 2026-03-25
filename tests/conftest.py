import asyncio
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.main import app
from app.db.session import get_db
from app.models.base import Base

TEST_DATABASE_URL = "postgresql+asyncpg://dfghj:supergjsecgjgjret@localhost:5432/mydatabase_test"


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    """Create all tables once before the session, drop after. Sync wrapper."""
    async def _run():
        engine = create_async_engine(TEST_DATABASE_URL, echo=False)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
        await engine.dispose()

    asyncio.run(_run())
    yield


@pytest.fixture(scope="session", autouse=True)
def setup_qdrant():
    """
    Reset the Qdrant 'documents' collection once per test session so
    vectors from previous runs don't bleed into assertions.
    Runs after setup_test_db (lexicographic fixture ordering is fine here
    because both are session-scoped and autouse).
    """
    from qdrant_client import QdrantClient
    from qdrant_client.models import Distance, VectorParams
    from app.services.embedder import get_embedding_dim
    from app.core.config import get_settings

    s = get_settings()
    qclient = QdrantClient(host=s.QDRANT_HOST, port=s.QDRANT_PORT)

    # Drop + recreate so each session starts with an empty collection
    existing = {c.name for c in qclient.get_collections().collections}
    if "documents" in existing:
        qclient.delete_collection("documents")
    qclient.create_collection(
        collection_name="documents",
        vectors_config=VectorParams(size=get_embedding_dim(), distance=Distance.COSINE),
    )
    yield


@pytest_asyncio.fixture
async def client():
    """Each test gets a fresh engine + session to avoid connection conflicts."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    TestSession = async_sessionmaker(bind=engine, expire_on_commit=False)

    async def override_get_db() -> AsyncSession:
        async with TestSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
    await engine.dispose()


@pytest_asyncio.fixture
async def auth_headers(client):
    """Signup + login, return Authorization headers."""
    await client.post("/auth/signup", json={
        "name": "Test User",
        "email": "testuser@example.com",
        "password": "testpassword123",
        "target_role": "Data Engineer",
    })
    resp = await client.post("/auth/login", json={
        "email": "testuser@example.com",
        "password": "testpassword123",
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
