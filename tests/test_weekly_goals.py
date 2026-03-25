"""
Integration tests for /api/weekly-goals
"""
import pytest
import datetime


def _this_monday() -> str:
    today = datetime.date.today()
    return str(today - datetime.timedelta(days=today.weekday()))


def _next_monday() -> str:
    today = datetime.date.today()
    days_ahead = 7 - today.weekday()
    return str(today + datetime.timedelta(days=days_ahead))


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_create_weekly_goal(client, auth_headers):
    resp = await client.post("/api/weekly-goals", headers=auth_headers, json={
        "week_start": _this_monday(),
        "title": "Master system design fundamentals",
        "category": "system_design",
        "priority": "high",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "Master system design fundamentals"
    assert data["status"] == "open"
    assert data["priority"] == "high"
    assert data["week_start"] == _this_monday()
    assert data["daily_total"] == 0
    assert data["daily_done"] == 0


@pytest.mark.asyncio
async def test_create_weekly_goal_normalises_to_monday(client, auth_headers):
    """Passing a mid-week date should be stored as the Monday of that week."""
    today = datetime.date.today()
    # Use Thursday of current week (weekday=3)
    thursday = today - datetime.timedelta(days=today.weekday()) + datetime.timedelta(days=3)
    resp = await client.post("/api/weekly-goals", headers=auth_headers, json={
        "week_start": str(thursday),
        "title": "Any goal for normalisation test",
        "priority": "med",
    })
    assert resp.status_code == 200
    monday = _this_monday()
    assert resp.json()["week_start"] == monday


# ---------------------------------------------------------------------------
# List / filter
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_list_weekly_goals(client, auth_headers):
    # Create two goals in different weeks
    await client.post("/api/weekly-goals", headers=auth_headers, json={
        "week_start": _this_monday(),
        "title": "This week goal",
        "priority": "med",
    })
    await client.post("/api/weekly-goals", headers=auth_headers, json={
        "week_start": _next_monday(),
        "title": "Next week goal",
        "priority": "low",
    })
    resp = await client.get("/api/weekly-goals", headers=auth_headers)
    assert resp.status_code == 200
    assert len(resp.json()) >= 2


@pytest.mark.asyncio
async def test_list_weekly_goals_filtered_by_week(client, auth_headers):
    await client.post("/api/weekly-goals", headers=auth_headers, json={
        "week_start": _this_monday(),
        "title": "Filtered week goal",
        "priority": "high",
    })
    resp = await client.get(f"/api/weekly-goals?week_start={_this_monday()}", headers=auth_headers)
    assert resp.status_code == 200
    for wg in resp.json():
        assert wg["week_start"] == _this_monday()


# ---------------------------------------------------------------------------
# Daily goal progress counter
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_weekly_goal_progress_counts(client, auth_headers):
    """daily_total and daily_done should reflect linked daily goals."""
    wg_resp = await client.post("/api/weekly-goals", headers=auth_headers, json={
        "week_start": _this_monday(),
        "title": "Progress tracking test",
        "priority": "med",
    })
    wg_id = wg_resp.json()["id"]

    today = str(datetime.date.today())
    # Create two daily goals linked to this weekly goal
    g1 = await client.post("/api/goals", headers=auth_headers, json={
        "date": today, "description": "Daily task 1", "priority": "med",
        "weekly_goal_id": wg_id,
    })
    g2 = await client.post("/api/goals", headers=auth_headers, json={
        "date": today, "description": "Daily task 2", "priority": "low",
        "weekly_goal_id": wg_id,
    })
    # Complete one
    await client.patch(f"/api/goals/{g1.json()['id']}", headers=auth_headers, json={"status": "completed"})

    resp = await client.get(f"/api/weekly-goals?week_start={_this_monday()}", headers=auth_headers)
    wg = next(w for w in resp.json() if w["id"] == wg_id)
    assert wg["daily_total"] == 2
    assert wg["daily_done"] == 1


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_update_weekly_goal_status(client, auth_headers):
    wg_resp = await client.post("/api/weekly-goals", headers=auth_headers, json={
        "week_start": _this_monday(),
        "title": "Goal to complete",
        "priority": "high",
    })
    wg_id = wg_resp.json()["id"]

    resp = await client.patch(f"/api/weekly-goals/{wg_id}", headers=auth_headers, json={
        "status": "done"
    })
    assert resp.status_code == 200
    assert resp.json()["status"] == "done"


@pytest.mark.asyncio
async def test_update_weekly_goal_not_found(client, auth_headers):
    resp = await client.patch("/api/weekly-goals/99999", headers=auth_headers, json={
        "status": "done"
    })
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_delete_weekly_goal(client, auth_headers):
    wg_resp = await client.post("/api/weekly-goals", headers=auth_headers, json={
        "week_start": _this_monday(),
        "title": "Goal to delete",
        "priority": "low",
    })
    wg_id = wg_resp.json()["id"]

    del_resp = await client.delete(f"/api/weekly-goals/{wg_id}", headers=auth_headers)
    assert del_resp.status_code == 204

    # Confirm it's gone
    list_resp = await client.get(f"/api/weekly-goals?week_start={_this_monday()}", headers=auth_headers)
    ids = [w["id"] for w in list_resp.json()]
    assert wg_id not in ids


@pytest.mark.asyncio
async def test_delete_weekly_goal_not_found(client, auth_headers):
    resp = await client.delete("/api/weekly-goals/99999", headers=auth_headers)
    assert resp.status_code == 404
