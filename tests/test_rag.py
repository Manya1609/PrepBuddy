"""
Phase 2 integration tests — RAG pipeline.

Covers:
  - Document upload triggers ingest (chunks + vectors land in Qdrant)
  - Semantic search returns relevant results
  - Result payload shape is correct
  - doc_type filter works
  - top_k parameter is respected
  - User isolation: user A cannot see user B's chunks
  - Search with no documents returns empty list (not an error)
  - Auth guards on search and delete
  - Delete removes vectors from Qdrant (doc_id gone from results)
  - Cannot delete another user's document

NOTE: BackgroundTasks with ASGITransport — Starlette awaits sync background
tasks via run_in_threadpool as part of the ASGI response lifecycle, so ingest
is complete before `await client.post()` returns in tests (no sleep needed).
"""
import io
import pytest

# ---------------------------------------------------------------------------
# Sample documents — long enough to produce multiple chunks
# ---------------------------------------------------------------------------

RESUME_TEXT = """\
Senior Data Engineer with 7 years of experience building large-scale data pipelines.

SKILLS
- Apache Spark, PySpark, Scala
- Apache Kafka for real-time event streaming
- dbt for data transformation and lineage
- Python, SQL, Bash scripting
- AWS (S3, Glue, EMR, Redshift, Lambda)
- Apache Airflow for pipeline orchestration

EXPERIENCE
Data Engineer at TechCorp (2020 – present)
- Designed and built ETL pipelines processing 10 TB/day using Apache Spark on EMR
- Implemented real-time fraud detection system using Kafka Streams, reducing fraud by 30%
- Reduced Redshift query costs by 40% through partition pruning and materialized views
- Led migration from legacy Oracle warehouse to modern dbt + Snowflake stack

Data Analyst at StartupXYZ (2017 – 2020)
- Built self-service dashboards using Tableau and Metabase
- Automated weekly reporting pipelines, saving 8 hours of manual work per week
- Wrote complex SQL queries to power business intelligence reports

EDUCATION
B.Tech Computer Science, IIT Bombay, 2017
"""

JD_TEXT = """\
We are hiring a Senior Data Engineer to join our growing platform team.

REQUIREMENTS
- 5+ years of hands-on data engineering experience
- Strong proficiency in Apache Spark and Python
- Experience with streaming technologies such as Kafka or Kinesis
- Knowledge of dbt and the modern data stack
- Cloud experience with AWS or GCP
- Strong SQL skills and data modelling experience

NICE TO HAVE
- Experience with Kubernetes and containerised workloads
- Machine learning pipeline experience (MLflow, SageMaker)
- Familiarity with data quality frameworks (Great Expectations)

ABOUT US
We are a fast-growing fintech startup building next-generation payment infrastructure.
Our data platform processes billions of transactions every month.
"""

NOTES_TEXT = "System design notes: consistent hashing, CAP theorem, LSM trees, B-trees."


def _resume_file(name: str = "resume.txt") -> dict:
    return {"file": (name, io.BytesIO(RESUME_TEXT.encode()), "text/plain")}


def _jd_file(name: str = "jd.txt") -> dict:
    return {"file": (name, io.BytesIO(JD_TEXT.encode()), "text/plain")}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _upload(client, headers, doc_type: str, text: bytes, filename: str):
    return await client.post(
        "/api/documents/upload",
        headers=headers,
        data={"doc_type": doc_type},
        files={"file": (filename, io.BytesIO(text), "text/plain")},
    )


async def _new_user(client, email: str, password: str = "pass12345"):
    await client.post("/auth/signup", json={"name": "tmp", "email": email, "password": password})
    resp = await client.post("/auth/login", json={"email": email, "password": password})
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


# ---------------------------------------------------------------------------
# Ingest smoke test
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_upload_triggers_ingest(client, auth_headers):
    """Upload succeeds and subsequent search returns at least one result."""
    upload_resp = await _upload(client, auth_headers, "resume", RESUME_TEXT.encode(), "resume.txt")
    assert upload_resp.status_code == 201

    resp = await client.get("/api/search?q=Spark+data+pipelines", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["query"] == "Spark data pipelines"
    assert len(data["results"]) >= 1


# ---------------------------------------------------------------------------
# Result payload shape
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_search_result_shape(client, auth_headers):
    """Every result contains the expected fields with correct types."""
    await _upload(client, auth_headers, "resume", RESUME_TEXT.encode(), "resume_shape.txt")

    resp = await client.get("/api/search?q=Kafka+streaming", headers=auth_headers)
    assert resp.status_code == 200
    results = resp.json()["results"]
    assert len(results) >= 1

    hit = results[0]
    assert isinstance(hit["score"], float)
    assert isinstance(hit["text"], str) and len(hit["text"]) > 0
    assert isinstance(hit["doc_id"], str)
    assert isinstance(hit["doc_type"], str)
    assert isinstance(hit["filename"], str)
    assert isinstance(hit["chunk_index"], int)


# ---------------------------------------------------------------------------
# doc_type filter
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_search_doc_type_filter(client, auth_headers):
    """doc_type=resume only returns chunks from resume documents."""
    await _upload(client, auth_headers, "resume", RESUME_TEXT.encode(), "resume_filter.txt")
    await _upload(client, auth_headers, "jd", JD_TEXT.encode(), "jd_filter.txt")

    resp = await client.get("/api/search?q=Python+Spark&doc_type=resume", headers=auth_headers)
    assert resp.status_code == 200
    results = resp.json()["results"]
    assert len(results) >= 1
    assert all(r["doc_type"] == "resume" for r in results)


@pytest.mark.asyncio
async def test_search_doc_type_jd_filter(client, auth_headers):
    """doc_type=jd only returns JD chunks."""
    await _upload(client, auth_headers, "jd", JD_TEXT.encode(), "jd_only.txt")

    resp = await client.get("/api/search?q=hiring+data+engineer&doc_type=jd", headers=auth_headers)
    assert resp.status_code == 200
    results = resp.json()["results"]
    assert len(results) >= 1
    assert all(r["doc_type"] == "jd" for r in results)


# ---------------------------------------------------------------------------
# top_k
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_search_top_k_limits_results(client, auth_headers):
    """top_k=2 returns at most 2 results."""
    await _upload(client, auth_headers, "resume", RESUME_TEXT.encode(), "resume_topk.txt")

    resp = await client.get("/api/search?q=data+engineer&top_k=2", headers=auth_headers)
    assert resp.status_code == 200
    assert len(resp.json()["results"]) <= 2


@pytest.mark.asyncio
async def test_search_top_k_default(client, auth_headers):
    """Without top_k, results are bounded by SEARCH_TOP_K (5 by default)."""
    await _upload(client, auth_headers, "resume", RESUME_TEXT.encode(), "resume_default_k.txt")

    resp = await client.get("/api/search?q=experience", headers=auth_headers)
    assert resp.status_code == 200
    assert len(resp.json()["results"]) <= 5


# ---------------------------------------------------------------------------
# Scores
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_search_results_ordered_by_score(client, auth_headers):
    """Results should be returned in descending cosine similarity order."""
    await _upload(client, auth_headers, "resume", RESUME_TEXT.encode(), "resume_order.txt")

    resp = await client.get("/api/search?q=Airflow+orchestration", headers=auth_headers)
    scores = [r["score"] for r in resp.json()["results"]]
    assert scores == sorted(scores, reverse=True)


# ---------------------------------------------------------------------------
# User isolation
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_search_user_isolation(client, auth_headers):
    """A second user cannot see the first user's document chunks."""
    await _upload(client, auth_headers, "resume", RESUME_TEXT.encode(), "private_resume.txt")

    other_headers = await _new_user(client, "rag_isolation@example.com")

    resp = await client.get("/api/search?q=Spark+pipelines", headers=other_headers)
    assert resp.status_code == 200
    # Other user has no documents; results must be empty
    assert resp.json()["results"] == []


# ---------------------------------------------------------------------------
# No documents
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_search_no_documents_returns_empty(client):
    """
    A brand-new user with no uploaded documents gets an empty result list,
    not an error.
    """
    headers = await _new_user(client, "rag_nodocs@example.com")
    resp = await client.get("/api/search?q=machine+learning", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["results"] == []


# ---------------------------------------------------------------------------
# Auth guards
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_search_requires_auth(client):
    resp = await client.get("/api/search?q=anything")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_search_invalid_token(client):
    resp = await client.get(
        "/api/search?q=anything",
        headers={"Authorization": "Bearer badtoken"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_search_missing_query_param(client, auth_headers):
    """q is required — missing it returns 422 Unprocessable Entity."""
    resp = await client.get("/api/search", headers=auth_headers)
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Delete + Qdrant cleanup
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_delete_removes_doc_from_postgres(client, auth_headers):
    """Deleted document no longer appears in GET /api/documents."""
    upload_resp = await _upload(client, auth_headers, "jd", JD_TEXT.encode(), "del_test.txt")
    doc_id = upload_resp.json()["id"]

    del_resp = await client.delete(f"/api/documents/{doc_id}", headers=auth_headers)
    assert del_resp.status_code == 204

    list_resp = await client.get("/api/documents", headers=auth_headers)
    ids = [d["id"] for d in list_resp.json()]
    assert doc_id not in ids


@pytest.mark.asyncio
async def test_delete_removes_vectors_from_qdrant(client, auth_headers):
    """
    After deleting a document, none of its chunks appear in search results
    for that specific doc_id.
    """
    # Use a fresh user so we start clean
    headers = await _new_user(client, "rag_delete_vec@example.com")

    upload_resp = await _upload(client, headers, "jd", JD_TEXT.encode(), "to_delete_vec.txt")
    doc_id = upload_resp.json()["id"]

    # Confirm vectors exist
    before = await client.get("/api/search?q=data+engineer+Spark", headers=headers)
    assert len(before.json()["results"]) >= 1

    # Delete
    await client.delete(f"/api/documents/{doc_id}", headers=headers)

    # Vectors for this doc_id must be gone
    after = await client.get("/api/search?q=data+engineer+Spark", headers=headers)
    remaining_doc_ids = {r["doc_id"] for r in after.json()["results"]}
    # Qdrant stores doc_id as str; upload response returns int → compare as str
    assert str(doc_id) not in remaining_doc_ids


@pytest.mark.asyncio
async def test_delete_other_user_doc_returns_404(client, auth_headers):
    """A user cannot delete another user's document (returns 404, not 403)."""
    upload_resp = await _upload(
        client, auth_headers, "notes", NOTES_TEXT.encode(), "notes_owned.txt"
    )
    doc_id = upload_resp.json()["id"]

    attacker_headers = await _new_user(client, "rag_attacker@example.com")
    resp = await client.delete(f"/api/documents/{doc_id}", headers=attacker_headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_nonexistent_doc_returns_404(client, auth_headers):
    # Document.id is an int; 999999 should not exist
    resp = await client.delete("/api/documents/999999", headers=auth_headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_requires_auth(client):
    resp = await client.delete("/api/documents/999999")
    assert resp.status_code == 401
