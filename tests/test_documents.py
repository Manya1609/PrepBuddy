import pytest
import io


@pytest.mark.asyncio
async def test_upload_document(client, auth_headers):
    file_content = b"Senior Data Engineer with 5 years experience in SQL, Python, Spark..."
    resp = await client.post(
        "/api/documents/upload",
        headers=auth_headers,
        data={"doc_type": "resume"},
        files={"file": ("resume.txt", io.BytesIO(file_content), "text/plain")},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["filename"] == "resume.txt"
    assert data["doc_type"] == "resume"
    assert "id" in data


@pytest.mark.asyncio
async def test_upload_jd(client, auth_headers):
    file_content = b"We are looking for a Data Engineer with Spark, Kafka, and dbt experience..."
    resp = await client.post(
        "/api/documents/upload",
        headers=auth_headers,
        data={"doc_type": "jd"},
        files={"file": ("google_de_jd.txt", io.BytesIO(file_content), "text/plain")},
    )
    assert resp.status_code == 201
    assert resp.json()["doc_type"] == "jd"


@pytest.mark.asyncio
async def test_get_documents(client, auth_headers):
    file_content = b"Some notes content"
    await client.post(
        "/api/documents/upload",
        headers=auth_headers,
        data={"doc_type": "notes"},
        files={"file": ("notes.txt", io.BytesIO(file_content), "text/plain")},
    )
    resp = await client.get("/api/documents", headers=auth_headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
    assert len(resp.json()) >= 1


@pytest.mark.asyncio
async def test_upload_unauthenticated(client):
    file_content = b"Some resume content"
    resp = await client.post(
        "/api/documents/upload",
        data={"doc_type": "resume"},
        files={"file": ("resume.txt", io.BytesIO(file_content), "text/plain")},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_delete_document(client, auth_headers):
    upload_resp = await client.post(
        "/api/documents/upload",
        headers=auth_headers,
        data={"doc_type": "feedback"},
        files={"file": ("feedback.txt", io.BytesIO(b"Interview feedback notes"), "text/plain")},
    )
    doc_id = upload_resp.json()["id"]

    del_resp = await client.delete(f"/api/documents/{doc_id}", headers=auth_headers)
    assert del_resp.status_code == 204


@pytest.mark.asyncio
async def test_delete_unauthenticated(client):
    resp = await client.delete("/api/documents/999999")
    assert resp.status_code == 401
