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
TEST_DB_URL = f"sqlite:///{TEST_DB_PATH}"
os.environ["DATABASE_URL"] = TEST_DB_URL

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.config as app_config  # noqa: E402
import app.database as app_database  # noqa: E402

# Rebind engine/SessionLocal even if earlier test modules already imported app.config
app_config.DATABASE_URL = TEST_DB_URL
app_database.engine.dispose()
app_database.engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
app_database.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=app_database.engine)

from app.main import app  # noqa: E402

app_database.init_db()
client = TestClient(app)


def teardown_module(module):
    app_database.engine.dispose()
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


def test_challan_pdf_endpoint_auth_and_generation():
    from app.database import SessionLocal, init_db
    from app.models import Camera, ViolationRecord, PlateEvidence

    init_db()
    event_id = str(uuid.uuid4())
    camera_id = f"CAM-{uuid.uuid4().hex[:6]}"
    db = SessionLocal()
    try:
        db.add(Camera(camera_id=camera_id, location_zone="Agra RTO Demo Zone", stream_source="demo.mp4"))
        db.add(
            ViolationRecord(
                event_id=event_id,
                camera_id=camera_id,
                vehicle_track_id=7,
                object_class="motorcycle",
                bbox_coords=[10, 20, 110, 220],
                detection_conf=0.88,
                violation_type="no_helmet",
            )
        )
        db.add(
            PlateEvidence(
                event_id=event_id,
                plate_text="UP80AB1234",
                ocr_confidence=0.91,
                media_path="data/evidence/sample.jpg",
                review_status="verified",
            )
        )
        db.commit()
    finally:
        db.close()

    # 1. Unauthenticated request is rejected
    unauth = client.get(f"/api/challans/{event_id}/pdf")
    assert unauth.status_code == 401

    # Register and log in as reviewer
    email = f"reviewer_{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/auth/register", json={
        "name": "Test Reviewer", "email": email, "password": "testpass123", "role": "reviewer",
    })
    token = client.post("/api/auth/login", json={"email": email, "password": "testpass123"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Before prepare_challan -> 400
    not_ready = client.get(f"/api/challans/{event_id}/pdf", headers=headers)
    assert not_ready.status_code == 400
    assert "not yet prepared" in not_ready.json()["detail"].lower()

    # 3. Prepare challan, then download PDF -> 200 application/pdf
    prep = client.post(f"/api/challans/prepare/{event_id}", headers=headers)
    assert prep.status_code == 200

    pdf_resp = client.get(f"/api/challans/{event_id}/pdf", headers=headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"].startswith("application/pdf")
    assert pdf_resp.content.startswith(b"%PDF-")
    assert len(pdf_resp.content) > 1000
