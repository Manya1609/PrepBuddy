"""
Integration tests for /api/notes
"""
import pytest


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_create_private_note(client, auth_headers):
    resp = await client.post("/api/notes", headers=auth_headers, json={
        "title": "Interview prep notes",
        "content": "Focus on system design and behavioural questions.",
        "visibility": "private",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "Interview prep notes"
    assert data["visibility"] == "private"
    assert data["application_id"] is None


@pytest.mark.asyncio
async def test_create_shared_note(client, auth_headers):
    resp = await client.post("/api/notes", headers=auth_headers, json={
        "title": "Shared resources",
        "content": "Great book: Designing Data-Intensive Applications",
        "visibility": "shared",
    })
    assert resp.status_code == 200
    assert resp.json()["visibility"] == "shared"


@pytest.mark.asyncio
async def test_create_note_linked_to_application(client, auth_headers):
    # Create an application first
    app_resp = await client.post("/api/applications", headers=auth_headers, json={
        "company": "Acme Corp",
        "role": "Senior Engineer",
        "date_applied": "2026-02-01",
        "status": "interview",
    })
    app_id = app_resp.json()["id"]

    resp = await client.post("/api/notes", headers=auth_headers, json={
        "title": "Acme interview notes",
        "content": "Round 1 was coding — focus on graphs next.",
        "visibility": "private",
        "application_id": app_id,
    })
    assert resp.status_code == 200
    assert resp.json()["application_id"] == app_id


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_list_notes_returns_own(client, auth_headers):
    await client.post("/api/notes", headers=auth_headers, json={
        "title": "List test note",
        "content": "Some content",
    })
    resp = await client.get("/api/notes", headers=auth_headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
    assert len(resp.json()) >= 1


@pytest.mark.asyncio
async def test_list_notes_filter_by_visibility(client, auth_headers):
    await client.post("/api/notes", headers=auth_headers, json={
        "title": "Private only",
        "content": "Private content",
        "visibility": "private",
    })
    resp = await client.get("/api/notes?visibility=private", headers=auth_headers)
    assert resp.status_code == 200
    for note in resp.json():
        assert note["visibility"] == "private"


@pytest.mark.asyncio
async def test_list_notes_filter_by_application(client, auth_headers):
    app_resp = await client.post("/api/applications", headers=auth_headers, json={
        "company": "Filter Corp",
        "role": "Engineer",
        "date_applied": "2026-02-01",
    })
    app_id = app_resp.json()["id"]

    await client.post("/api/notes", headers=auth_headers, json={
        "title": "App-linked note",
        "content": "Notes for Filter Corp",
        "application_id": app_id,
    })

    resp = await client.get(f"/api/notes?application_id={app_id}", headers=auth_headers)
    assert resp.status_code == 200
    assert all(n["application_id"] == app_id for n in resp.json())


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_update_note(client, auth_headers):
    create_resp = await client.post("/api/notes", headers=auth_headers, json={
        "title": "Original title",
        "content": "Original content",
    })
    note_id = create_resp.json()["id"]

    resp = await client.patch(f"/api/notes/{note_id}", headers=auth_headers, json={
        "title": "Updated title",
        "content": "Updated content",
        "visibility": "shared",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "Updated title"
    assert data["visibility"] == "shared"


@pytest.mark.asyncio
async def test_update_note_not_found(client, auth_headers):
    resp = await client.patch("/api/notes/99999", headers=auth_headers, json={
        "title": "No note here"
    })
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_delete_note(client, auth_headers):
    create_resp = await client.post("/api/notes", headers=auth_headers, json={
        "title": "Delete me",
        "content": "Temporary note",
    })
    note_id = create_resp.json()["id"]

    del_resp = await client.delete(f"/api/notes/{note_id}", headers=auth_headers)
    assert del_resp.status_code == 204

    # Confirm it's gone — can't fetch it directly but list should exclude it
    list_resp = await client.get("/api/notes", headers=auth_headers)
    ids = [n["id"] for n in list_resp.json()]
    assert note_id not in ids


@pytest.mark.asyncio
async def test_delete_note_not_found(client, auth_headers):
    resp = await client.delete("/api/notes/99999", headers=auth_headers)
    assert resp.status_code == 404
