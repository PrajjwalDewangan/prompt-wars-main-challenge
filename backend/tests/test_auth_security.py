"""Security & auth isolation tests: 401, 403 IDOR, token tampering, headers."""

from app.security import create_access_token, hash_password, verify_password


def test_password_scrypt_hash_and_verify():
    pw = "SuperStrongPassword!2026"
    h1 = hash_password(pw)
    h2 = hash_password(pw)
    assert h1 != h2  # Per-user random salt
    assert verify_password(pw, h1) is True
    assert verify_password("wrong-password", h1) is False


def test_unauthenticated_endpoints_return_401(client):
    assert client.get("/api/workspaces").status_code == 401
    assert client.post("/api/workspaces", json={"name": "Nope", "mode": "personal"}).status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_tampered_bearer_token_returns_401(client):
    token = create_access_token("usr_1", "a@example.com", "Alice")
    tampered = token[:-3] + "XXX"
    res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {tampered}"})
    assert res.status_code == 401


def test_cross_user_workspace_idor_returns_403(client):
    r1 = client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "password": "password123", "display_name": "Alice"},
    )
    assert r1.status_code == 201
    alice_token = r1.json()["access_token"]
    alice_ws = r1.json()["default_workspace_id"]

    r2 = client.post(
        "/api/auth/register",
        json={"email": "bob@example.com", "password": "password456", "display_name": "Bob"},
    )
    assert r2.status_code == 201
    bob_headers = {"Authorization": f"Bearer {r2.json()['access_token']}"}

    # Bob must NOT be able to read, analyze, or delete Alice's workspace
    assert client.get(f"/api/workspaces/{alice_ws}", headers=bob_headers).status_code == 403
    assert client.get(f"/api/workspaces/{alice_ws}/evidence", headers=bob_headers).status_code == 403
    assert client.post(f"/api/workspaces/{alice_ws}/analyze", headers=bob_headers).status_code == 403
    assert client.delete(f"/api/workspaces/{alice_ws}", headers=bob_headers).status_code == 403

    # Alice can access her own workspace
    alice_headers = {"Authorization": f"Bearer {alice_token}"}
    assert client.get(f"/api/workspaces/{alice_ws}", headers=alice_headers).status_code == 200


def test_security_headers_present(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
