"""Verify first-run campus and staff provisioning against an empty database."""

import sys

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.manage import main


def invoke(monkeypatch, *arguments):
    monkeypatch.setattr(sys, "argv", ["python -m app.manage", *arguments])
    main()


def test_operator_creates_campus_and_bootstraps_only_first_super_admin(monkeypatch):
    with pytest.raises(SystemExit, match="2"):
        invoke(monkeypatch, "add-campus", "TEST", "Test University", "Test City", "91", "0")
    invoke(monkeypatch, "add-campus", "TEST", "Test University", "Test City", "50", "0")
    with pytest.raises(SystemExit, match="2"):
        invoke(monkeypatch, "bootstrap-admin", "staff@example.test")

    # TestClient without a lifespan keeps the operator's fresh database unseeded.
    client = TestClient(app)
    try:
        assert client.get("/api/campuses").json()["campuses"][0]["code"] == "TEST"
        registered = client.post("/api/auth/register", json={
            "full_name": "Test Staff", "email": "staff@example.test", "password": "TestPassword123!",
        })
        assert registered.status_code == 200
        invoke(monkeypatch, "bootstrap-admin", "STAFF@example.test")
        headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
        assert client.get("/api/admin/users", headers=headers).json()["users"][0]["role"] == "super_admin"
        with pytest.raises(SystemExit, match="2"):
            invoke(monkeypatch, "bootstrap-admin", "staff@example.test")
    finally:
        client.close()
