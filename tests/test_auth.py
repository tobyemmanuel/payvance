"""
tests/test_auth.py — Auth endpoint tests using pytest + pytest-flask.

Run:
  pytest tests/ -v
"""

import pytest
from app import create_app, db
from config import TestingConfig


@pytest.fixture(scope="session")
def app():
    """Create a test app with an in-memory SQLite DB."""
    app = create_app(TestingConfig)
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()


@pytest.fixture(scope="session")
def client(app):
    return app.test_client()


@pytest.fixture(scope="session")
def auth_headers(client):
    """Register + login a test user and return JWT headers."""
    client.post("/api/v1/auth/register", json={
        "first_name": "Test",
        "last_name":  "User",
        "email":      "test@payvance.com",
        "password":   "Test@123456",
    })
    resp   = client.post("/api/v1/auth/login", json={
        "email":    "test@payvance.com",
        "password": "Test@123456",
    })
    token  = resp.get_json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ── Auth tests ────────────────────────────────────────────────────────────────

class TestRegister:
    def test_register_success(self, client):
        resp = client.post("/api/v1/auth/register", json={
            "first_name": "New",
            "last_name":  "User",
            "email":      "newuser@payvance.com",
            "password":   "NewPass@123",
        })
        assert resp.status_code == 201
        assert resp.get_json()["success"] is True

    def test_register_duplicate_email(self, client):
        data = {"first_name": "Dup", "last_name": "User", "email": "dup@payvance.com", "password": "Test@1234"}
        client.post("/api/v1/auth/register", json=data)
        resp = client.post("/api/v1/auth/register", json=data)
        assert resp.status_code == 400

    def test_register_missing_fields(self, client):
        resp = client.post("/api/v1/auth/register", json={"email": "bad@bad.com"})
        assert resp.status_code == 400


class TestLogin:
    def test_login_success(self, client):
        resp = client.post("/api/v1/auth/login", json={
            "email": "test@payvance.com", "password": "Test@123456"
        })
        assert resp.status_code == 200
        data = resp.get_json()["data"]
        assert "access_token" in data
        assert "refresh_token" in data

    def test_login_wrong_password(self, client):
        resp = client.post("/api/v1/auth/login", json={
            "email": "test@payvance.com", "password": "wrongpass"
        })
        assert resp.status_code == 401

    def test_login_unknown_email(self, client):
        resp = client.post("/api/v1/auth/login", json={
            "email": "nobody@nowhere.com", "password": "pass"
        })
        assert resp.status_code == 401


# ── User profile tests ────────────────────────────────────────────────────────

class TestUserProfile:
    def test_get_profile(self, client, auth_headers):
        resp = client.get("/api/v1/users/me", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.get_json()["data"]["email"] == "test@payvance.com"

    def test_update_profile(self, client, auth_headers):
        resp = client.put("/api/v1/users/me", headers=auth_headers, json={
            "first_name": "Updated", "last_name": "Name"
        })
        assert resp.status_code == 200
        assert resp.get_json()["data"]["first_name"] == "Updated"

    def test_get_accounts(self, client, auth_headers):
        resp = client.get("/api/v1/users/me/accounts", headers=auth_headers)
        assert resp.status_code == 200
        # User should have 1 auto-created account
        assert len(resp.get_json()["data"]) >= 1


# ── Account tests ─────────────────────────────────────────────────────────────

class TestAccounts:
    def test_create_account(self, client, auth_headers):
        resp = client.post("/api/v1/accounts", headers=auth_headers, json={
            "account_type": "current"
        })
        assert resp.status_code == 201

    def test_account_lookup_not_found(self, client, auth_headers):
        resp = client.get("/api/v1/accounts/lookup?account_number=0000000000", headers=auth_headers)
        assert resp.status_code == 404

    def test_account_balance(self, client, auth_headers):
        # Get accounts first
        accounts_resp = client.get("/api/v1/users/me/accounts", headers=auth_headers)
        acct_id = accounts_resp.get_json()["data"][0]["id"]
        resp = client.get(f"/api/v1/accounts/{acct_id}/balance", headers=auth_headers)
        assert resp.status_code == 200
        assert "balance" in resp.get_json()["data"]


# ── Transaction tests ─────────────────────────────────────────────────────────

class TestTransactions:
    def test_list_transactions(self, client, auth_headers):
        resp = client.get("/api/v1/transactions/", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert "data" in data
        assert "meta" in data

    def test_list_with_filters(self, client, auth_headers):
        resp = client.get(
            "/api/v1/transactions/?direction=debit&status=success",
            headers=auth_headers
        )
        assert resp.status_code == 200


# ── Protected route tests ─────────────────────────────────────────────────────

class TestProtectedRoutes:
    def test_no_token_returns_401(self, client):
        resp = client.get("/api/v1/users/me")
        assert resp.status_code == 401

    def test_admin_route_blocked_for_user(self, client, auth_headers):
        resp = client.get("/api/v1/admin/users", headers=auth_headers)
        assert resp.status_code == 403

    def test_invalid_token(self, client):
        resp = client.get("/api/v1/users/me", headers={"Authorization": "Bearer badtoken"})
        assert resp.status_code in (401, 422)
