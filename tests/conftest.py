import os

os.environ["HMS_DATABASE_URL"] = "sqlite://"
os.environ["HMS_SECRET_KEY"] = "test-secret"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from hms.db import Base, SessionLocal, engine  # noqa: E402
from hms.main import app  # noqa: E402
from hms.seed import seed  # noqa: E402


@pytest.fixture()
def db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        seed(session)
        yield session


@pytest.fixture()
def client(db):
    with TestClient(app) as c:
        yield c


def login(client, username, password):
    r = client.post("/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def admin(client):
    return login(client, "admin", "admin123")


@pytest.fixture()
def reception(client):
    return login(client, "reception", "reception123")


@pytest.fixture()
def doctor(client):
    return login(client, "dr.mehta", "doctor123")


@pytest.fixture()
def patient(client):
    return login(client, "rohan", "patient123")
