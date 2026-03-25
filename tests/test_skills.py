import pytest
import datetime


@pytest.mark.asyncio
async def test_create_skill(client, auth_headers):
    resp = await client.post("/api/skills", headers=auth_headers, json={
        "skill_name": "SQL",
        "current_level": 3,
        "target_level": 5,
        "last_practiced": str(datetime.date.today()),
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["skill_name"] == "SQL"
    assert data["current_level"] == 3
    assert data["target_level"] == 5


@pytest.mark.asyncio
async def test_get_skills(client, auth_headers):
    await client.post("/api/skills", headers=auth_headers, json={
        "skill_name": "Python",
        "current_level": 4,
        "target_level": 5,
    })
    resp = await client.get("/api/skills", headers=auth_headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
    assert len(resp.json()) >= 1


@pytest.mark.asyncio
async def test_update_skill(client, auth_headers):
    create_resp = await client.post("/api/skills", headers=auth_headers, json={
        "skill_name": "System Design",
        "current_level": 2,
        "target_level": 5,
    })
    skill_id = create_resp.json()["id"]

    resp = await client.patch(f"/api/skills/{skill_id}", headers=auth_headers, json={
        "current_level": 3,
        "last_practiced": str(datetime.date.today()),
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["current_level"] == 3
    assert data["last_practiced"] is not None


@pytest.mark.asyncio
async def test_update_skill_not_found(client, auth_headers):
    resp = await client.patch("/api/skills/99999", headers=auth_headers, json={
        "current_level": 5
    })
    assert resp.status_code == 404
