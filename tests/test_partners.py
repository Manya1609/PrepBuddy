"""
Integration tests for /api/partners (invite, accept, decline, view, unlink)

Tests that create a *linked* pair always use fresh users for both sides so
testuser@example.com (the default auth_headers user) is never permanently linked,
keeping tests independent of run order.
"""
import pytest

PARTNER_EMAIL = "partner@example.com"


async def _register_and_login(client, name: str, email: str, password: str = "testpass999") -> dict:
    """Register + login a user and return their auth headers."""
    await client.post("/auth/signup", json={
        "name": name,
        "email": email,
        "password": password,
        "target_role": "Software Engineer",
    })
    resp = await client.post("/auth/login", json={"email": email, "password": password})
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# Invite (pending only — testuser never gets linked)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_invite_partner(client, auth_headers):
    await _register_and_login(client, "Partner User", PARTNER_EMAIL)

    resp = await client.post("/api/partners/invite", headers=auth_headers, json={
        "email": PARTNER_EMAIL
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["to_email"] == PARTNER_EMAIL
    assert data["status"] == "pending"


@pytest.mark.asyncio
async def test_invite_self_rejected(client, auth_headers):
    """Inviting your own email should return 400."""
    me_resp = await client.get("/auth/me", headers=auth_headers)
    my_email = me_resp.json()["email"]

    resp = await client.post("/api/partners/invite", headers=auth_headers, json={
        "email": my_email
    })
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_invite_nonexistent_user(client, auth_headers):
    resp = await client.post("/api/partners/invite", headers=auth_headers, json={
        "email": "doesnotexist@nowhere.com"
    })
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_duplicate_invite_rejected(client, auth_headers):
    """Sending a second pending invite to the same person returns 400."""
    await _register_and_login(client, "Dup Partner", "dup@example.com")

    await client.post("/api/partners/invite", headers=auth_headers, json={"email": "dup@example.com"})
    resp = await client.post("/api/partners/invite", headers=auth_headers, json={"email": "dup@example.com"})
    assert resp.status_code == 400


# ---------------------------------------------------------------------------
# List pending invites
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_list_pending_invites(client, auth_headers):
    partner_headers = await _register_and_login(client, "Invite Receiver", "receiver@example.com")

    await client.post("/api/partners/invite", headers=auth_headers, json={
        "email": "receiver@example.com"
    })

    resp = await client.get("/api/partners/invites", headers=partner_headers)
    assert resp.status_code == 200
    invites = resp.json()
    assert any(inv["status"] == "pending" for inv in invites)


# ---------------------------------------------------------------------------
# Accept — uses fresh pair so testuser stays unlinked
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_accept_invite_links_both_users(client):
    inviter_headers = await _register_and_login(client, "Accept Inviter", "accept_inviter@example.com")
    accepter_headers = await _register_and_login(client, "Accepter", "accepter@example.com")

    invite_resp = await client.post("/api/partners/invite", headers=inviter_headers, json={
        "email": "accepter@example.com"
    })
    invite_id = invite_resp.json()["id"]

    accept_resp = await client.post(f"/api/partners/accept/{invite_id}", headers=accepter_headers)
    assert accept_resp.status_code == 200
    partner_info = accept_resp.json()
    assert "id" in partner_info
    assert "name" in partner_info

    me_resp = await client.get("/api/partners/me", headers=inviter_headers)
    assert me_resp.status_code == 200
    assert "partner" in me_resp.json()

    them_resp = await client.get("/api/partners/me", headers=accepter_headers)
    assert them_resp.status_code == 200


# ---------------------------------------------------------------------------
# Decline (pending only — testuser not linked by this test)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_decline_invite(client, auth_headers):
    partner_headers = await _register_and_login(client, "Decliner", "decliner@example.com")

    invite_resp = await client.post("/api/partners/invite", headers=auth_headers, json={
        "email": "decliner@example.com"
    })
    invite_id = invite_resp.json()["id"]

    resp = await client.post(f"/api/partners/decline/{invite_id}", headers=partner_headers)
    assert resp.status_code == 204

    list_resp = await client.get("/api/partners/invites", headers=partner_headers)
    ids = [inv["id"] for inv in list_resp.json()]
    assert invite_id not in ids


# ---------------------------------------------------------------------------
# View partner progress — fresh pair
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_partner_progress(client):
    inviter_headers = await _register_and_login(client, "Progress Inviter", "progress_inviter@example.com")
    partner_headers = await _register_and_login(client, "Progress Partner", "progress@example.com")

    invite_resp = await client.post("/api/partners/invite", headers=inviter_headers, json={
        "email": "progress@example.com"
    })
    await client.post(
        f"/api/partners/accept/{invite_resp.json()['id']}",
        headers=partner_headers,
    )

    await client.post("/api/skills", headers=partner_headers, json={
        "skill_name": "Kubernetes",
        "current_level": 2,
        "target_level": 4,
    })

    resp = await client.get("/api/partners/me", headers=inviter_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "skills" in data
    assert any(s["skill_name"] == "Kubernetes" for s in data["skills"])
    assert "today_goals" in data
    assert "weekly_goals" in data


@pytest.mark.asyncio
async def test_get_partner_no_partner(client):
    """Calling /me without a linked partner returns 404."""
    solo_headers = await _register_and_login(client, "Solo User", "solo@example.com")
    resp = await client.get("/api/partners/me", headers=solo_headers)
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Unlink — fresh pair
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_unlink_partner(client):
    inviter_headers = await _register_and_login(client, "Unlinker A", "unlinker_a@example.com")
    partner_headers = await _register_and_login(client, "Unlinker B", "unlinker_b@example.com")

    invite_resp = await client.post("/api/partners/invite", headers=inviter_headers, json={
        "email": "unlinker_b@example.com"
    })
    await client.post(f"/api/partners/accept/{invite_resp.json()['id']}", headers=partner_headers)

    del_resp = await client.delete("/api/partners", headers=inviter_headers)
    assert del_resp.status_code == 204

    assert (await client.get("/api/partners/me", headers=inviter_headers)).status_code == 404
    assert (await client.get("/api/partners/me", headers=partner_headers)).status_code == 404


@pytest.mark.asyncio
async def test_unlink_when_no_partner(client):
    solo_headers = await _register_and_login(client, "No Partner", "nopartner@example.com")
    resp = await client.delete("/api/partners", headers=solo_headers)
    assert resp.status_code == 400
