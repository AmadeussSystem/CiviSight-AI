"""
API tests covering auth + RBAC (WB-04: unauthenticated request to
/api/challans/prepare returns 401/403) using FastAPI's TestClient against
an isolated SQLite file so these tests never touch a developer's real DB.
"""
import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

TEST_DB_PATH = Path(__file__).resolve().parent / f"test_{uuid.uuid4().hex}.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)


def teardown_module(module):
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


def test_health_check():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_register_and_login_roundtrip():
    # NOTE: email-validator (>=2.x) rejects ".local"/".test" as reserved
    # special-use TLDs, so synthetic test addresses must use an ordinary
    # domain like example.com to pass pydantic.EmailStr validation.
    email = f"operator_{uuid.uuid4().hex[:8]}@example.com"
    register_resp = client.post("/api/auth/register", json={
        "name": "Test Operator", "email": email, "password": "testpass123", "role": "operator",
    })
    assert register_resp.status_code == 201
    assert register_resp.json()["role"] == "operator"

    login_resp = client.post("/api/auth/login", json={"email": email, "password": "testpass123"})
    assert login_resp.status_code == 200
    assert "access_token" in login_resp.json()


def test_wb04_unauthenticated_challan_prepare_is_rejected():
    resp = client.post("/api/challans/prepare/does-not-exist")
    assert resp.status_code in (401, 403)


def test_wrong_role_cannot_prepare_challan():
    email = f"operator_{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/auth/register", json={
        "name": "Operator Only", "email": email, "password": "testpass123", "role": "operator",
    })
    login_resp = client.post("/api/auth/login", json={"email": email, "password": "testpass123"})
    token = login_resp.json()["access_token"]

    resp = client.post(
        "/api/challans/prepare/does-not-exist",
        headers={"Authorization": f"Bearer {token}"},
    )
    # An operator (not reviewer/admin) must be forbidden from preparing challans.
    assert resp.status_code == 403
