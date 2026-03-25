import pytest
import datetime


@pytest.mark.asyncio
async def test_create_application(client, auth_headers):
    resp = await client.post("/api/applications", headers=auth_headers, json={
        "company": "Google",
        "role": "Data Engineer",
        "date_applied": str(datetime.date.today()),
        "status": "applied",
        "job_url": "https://careers.google.com/jobs/123",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["company"] == "Google"
    assert data["role"] == "Data Engineer"
    assert data["status"] == "applied"
    assert data["interview_rounds_cleared"] == 0


@pytest.mark.asyncio
async def test_get_applications(client, auth_headers):
    await client.post("/api/applications", headers=auth_headers, json={
        "company": "Amazon",
        "role": "SDE-2",
        "date_applied": str(datetime.date.today()),
    })
    resp = await client.get("/api/applications", headers=auth_headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
    assert len(resp.json()) >= 1


@pytest.mark.asyncio
async def test_update_application_status(client, auth_headers):
    create_resp = await client.post("/api/applications", headers=auth_headers, json={
        "company": "Meta",
        "role": "ML Engineer",
        "date_applied": str(datetime.date.today()),
    })
    app_id = create_resp.json()["id"]

    resp = await client.patch(f"/api/applications/{app_id}", headers=auth_headers, json={
        "status": "interview",
        "interview_rounds_cleared": 1,
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "interview"
    assert data["interview_rounds_cleared"] == 1


@pytest.mark.asyncio
async def test_update_application_not_found(client, auth_headers):
    resp = await client.patch("/api/applications/99999", headers=auth_headers, json={
        "status": "rejected"
    })
    assert resp.status_code == 404
