import pytest
import datetime


@pytest.mark.asyncio
async def test_create_goal(client, auth_headers):
    resp = await client.post("/api/goals", headers=auth_headers, json={
        "date": str(datetime.date.today()),
        "description": "Solve 3 LeetCode mediums",
        "category": "coding",
        "priority": "high",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["description"] == "Solve 3 LeetCode mediums"
    assert data["status"] == "pending"
    assert data["source"] == "self"
    assert data["priority"] == "high"


@pytest.mark.asyncio
async def test_get_goals(client, auth_headers):
    await client.post("/api/goals", headers=auth_headers, json={
        "date": str(datetime.date.today()),
        "description": "Read system design chapter",
        "priority": "med",
    })
    resp = await client.get("/api/goals", headers=auth_headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
    assert len(resp.json()) >= 1


@pytest.mark.asyncio
async def test_update_goal_status(client, auth_headers):
    create_resp = await client.post("/api/goals", headers=auth_headers, json={
        "date": str(datetime.date.today()),
        "description": "Complete mock interview",
        "priority": "high",
    })
    goal_id = create_resp.json()["id"]

    resp = await client.patch(f"/api/goals/{goal_id}", headers=auth_headers, json={
        "status": "completed"
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "completed"
    assert data["completed_at"] is not None


@pytest.mark.asyncio
async def test_update_goal_skip(client, auth_headers):
    create_resp = await client.post("/api/goals", headers=auth_headers, json={
        "date": str(datetime.date.today()),
        "description": "Update resume",
        "priority": "low",
    })
    goal_id = create_resp.json()["id"]

    resp = await client.patch(f"/api/goals/{goal_id}", headers=auth_headers, json={
        "status": "skipped"
    })
    assert resp.status_code == 200
    assert resp.json()["status"] == "skipped"


@pytest.mark.asyncio
async def test_update_goal_not_found(client, auth_headers):
    resp = await client.patch("/api/goals/99999", headers=auth_headers, json={
        "status": "completed"
    })
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_goals_by_status(client, auth_headers):
    resp = await client.get("/api/goals?status=pending", headers=auth_headers)
    assert resp.status_code == 200
    for goal in resp.json():
        assert goal["status"] == "pending"
