import pytest
import datetime


@pytest.mark.asyncio
async def test_create_log(client, auth_headers):
    resp = await client.post("/api/logs", headers=auth_headers, json={
        "date": str(datetime.date.today()),
        "topics": ["SQL", "LeetCode"],
        "hours_spent": 3.5,
        "problems_solved": 5,
        "mood_score": 8,
        "notes": "Solved two medium problems today",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["topics"] == ["SQL", "LeetCode"]
    assert data["hours_spent"] == 3.5
    assert data["problems_solved"] == 5
    assert data["mood_score"] == 8


@pytest.mark.asyncio
async def test_get_logs(client, auth_headers):
    await client.post("/api/logs", headers=auth_headers, json={
        "date": str(datetime.date.today()),
        "topics": ["System Design"],
        "hours_spent": 2.0,
        "problems_solved": 0,
    })
    resp = await client.get("/api/logs", headers=auth_headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
    assert len(resp.json()) >= 1


@pytest.mark.asyncio
async def test_get_logs_by_date(client, auth_headers):
    today = str(datetime.date.today())
    await client.post("/api/logs", headers=auth_headers, json={
        "date": today,
        "topics": ["Python"],
        "hours_spent": 1.0,
        "problems_solved": 2,
    })
    resp = await client.get(f"/api/logs?date={today}", headers=auth_headers)
    assert resp.status_code == 200
    for log in resp.json():
        assert log["date"] == today


@pytest.mark.asyncio
async def test_create_log_unauthenticated(client):
    resp = await client.post("/api/logs", json={
        "date": str(datetime.date.today()),
        "topics": ["SQL"],
        "hours_spent": 1.0,
        "problems_solved": 0,
    })
    assert resp.status_code == 401
