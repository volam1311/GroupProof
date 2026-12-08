import os
import tempfile

_db_file = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["GROUPPROOF_DATABASE_URL"] = f"sqlite:///{_db_file}"
os.environ["GROUPPROOF_SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hs256"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import models  # noqa: E402, F401
from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.ratelimit import auth_limit, webhook_limit  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    auth_limit.reset()
    webhook_limit.reset()
    yield


def make_client(name: str, email: str | None = None) -> TestClient:
    client = TestClient(app)
    email = email or f"{name.lower()}@example.edu"
    response = client.post(
        "/api/auth/signup", json={"email": email, "name": name, "password": "correct-horse"}
    )
    assert response.status_code == 201, response.text
    client.user = response.json()
    return client


@pytest.fixture
def client_factory():
    return make_client


def create_project(client: TestClient, **overrides) -> dict:
    body = {
        "name": "CampusBite web app",
        "description": "Group assignment",
        "course": "SWE40001",
        "deadline": "2026-12-20T23:59:00Z",
    } | overrides
    response = client.post("/api/projects", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def join(owner: TestClient, member: TestClient, project_id: int) -> dict:
    invite = owner.post(f"/api/projects/{project_id}/invitations", json={}).json()
    response = member.post(f"/api/invitations/{invite['token']}/accept")
    assert response.status_code == 200, response.text
    return response.json()["me"]
