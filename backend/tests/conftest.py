import os
import tempfile
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///" + str(
    Path(tempfile.mkdtemp()) / "test.sqlite"
)
os.environ["ATTACHMENTS_DIR"] = tempfile.mkdtemp()
os.environ["APP_ORIGIN"] = "http://testserver"
import pytest
from fastapi.testclient import TestClient
from app.db import Base, engine, SessionLocal, Account
from app.main import app
from app.security import hasher


@pytest.fixture(autouse=True)
def database():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal.begin() as db:
        db.add(
            Account(
                id=1,
                username="prova",
                password_hash=hasher.hash("ContrasenyaFicticia123!"),
                first_name="Usuari",
                last_name="Fictici",
            )
        )
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def logged(client):
    client.headers["Origin"] = "http://testserver"
    r = client.post(
        "/api/login", json={"username": "prova", "password": "ContrasenyaFicticia123!"}
    )
    assert r.status_code == 200, r.text
    client.headers["X-CSRF-Token"] = r.json()["csrf"]
    return client
