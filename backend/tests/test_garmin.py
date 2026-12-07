from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from unittest.mock import MagicMock

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select

from app import garmin
from app.db import GarminCredential, SessionLocal
from test_api import doc, post
from test_permissions import add, admin, login

KEY = "clau-personal-ficticia-de-garmin"
NEXT_KEY = "clau-substituta-ficticia"
TOKEN = b"eyJhbGciOiJSUzI1NiJ9.eyJleHAiOjE5MDAwMDAwMDB9.c2lnbmF0dXJl"


@pytest.fixture
def secret(monkeypatch):
    key = Fernet.generate_key()
    monkeypatch.setenv("GARMIN_ENCRYPTION_KEY", key.decode())
    return Fernet(key)


def test_lifecycle_and_encrypted_storage(logged, secret, caplog):
    assert logged.get("/api/garmin").json() == {"available": True, "configured": False}
    assert logged.get("/api/garmin").headers["cache-control"] == "no-store"
    assert logged.post("/api/garmin/test").status_code == 409
    assert logged.post("/api/garmin", json={"key": KEY}, headers={"X-CSRF-Token": ""}).status_code == 403
    assert post(logged, doc()).status_code == 200
    created = logged.post("/api/garmin", json={"key": KEY})
    assert created.status_code == 201
    assert created.json() == {"available": True, "configured": True}
    with SessionLocal() as db:
        encrypted = db.scalar(select(GarminCredential.encrypted_key))
    assert KEY.encode() not in encrypted
    assert secret.decrypt(encrypted).decode() == KEY
    assert logged.post("/api/garmin", json={"key": NEXT_KEY}).status_code == 409
    with SessionLocal() as db:
        assert db.scalar(select(GarminCredential.encrypted_key)) == encrypted
    for path in ("/api/garmin", "/api/me", "/api/export"):
        response = logged.get(path)
        assert KEY not in response.text and encrypted.decode() not in response.text
    malformed = f"{KEY}\n{NEXT_KEY}"
    invalid = logged.post("/api/garmin", json={"key": malformed})
    assert invalid.status_code == 422
    assert KEY not in invalid.text and NEXT_KEY not in invalid.text and KEY not in caplog.text
    assert logged.delete("/api/garmin").json() == {"available": True, "configured": False}
    assert logged.get("/api/workouts/synthetic-1").status_code == 200
    assert logged.post("/api/garmin", json={"key": NEXT_KEY}).status_code == 201
    with SessionLocal() as db:
        assert secret.decrypt(db.scalar(select(GarminCredential.encrypted_key))).decode() == NEXT_KEY


def test_unavailable_secret_does_not_break_sports(logged, monkeypatch, secret):
    assert logged.post("/api/garmin", json={"key": KEY}).status_code == 201
    monkeypatch.delenv("GARMIN_ENCRYPTION_KEY")
    assert logged.get("/api/garmin").json() == {"available": False, "configured": True}
    assert logged.post("/api/garmin/test").status_code == 503
    assert logged.get("/api/workouts").status_code == 200
    assert logged.delete("/api/garmin").json() == {"available": False, "configured": False}
    monkeypatch.setenv("GARMIN_ENCRYPTION_KEY", "secret-invalid")
    assert logged.post("/api/garmin", json={"key": KEY}).status_code == 503
    with SessionLocal() as db:
        assert db.scalar(select(GarminCredential)) is None


def test_garmin_credential_permissions(logged, secret):
    assert logged.post("/api/garmin", json={"key": KEY}).status_code == 201
    with ExitStack() as stack:
        administrator, _ = admin(stack)
        athlete_id = logged.get("/api/me").json()["id"]
        add(administrator, "atleta-b")
        add(administrator, "entrenador", "coach", (athlete_id,))
        add(administrator, "convidat", "guest")
        b = login(stack, "atleta-b")
        assert b.get("/api/garmin", params={"athlete_id": athlete_id}).json() == {
            "available": True, "configured": False,
        }
        assert b.post("/api/garmin", json={"key": NEXT_KEY}).status_code == 201
        assert b.delete("/api/garmin").status_code == 200
        assert logged.get("/api/garmin").json()["configured"]
        for denied in (administrator, login(stack, "entrenador"), login(stack, "convidat")):
            assert denied.get("/api/garmin", params={"athlete_id": athlete_id}).status_code == 403
            assert denied.post("/api/garmin", json={"key": NEXT_KEY}).status_code == 403
            assert denied.post("/api/garmin/test").status_code == 403
            assert denied.delete("/api/garmin").status_code == 403
        assert logged.get("/api/garmin").json()["configured"]


def test_concurrent_save_has_one_winner(logged, secret):
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(logged.post, "/api/garmin", json={"key": value})
            for value in (KEY, NEXT_KEY)
        ]
        assert sorted(future.result().status_code for future in futures) == [201, 409]
    with SessionLocal() as db:
        assert len(list(db.scalars(select(GarminCredential)))) == 1


@pytest.mark.parametrize(
    ("upstream_status", "body", "expected", "message"),
    [
        (200, TOKEN, 200, "Connexió amb Garmin Connect correcta."),
        (200, b"resposta HTML", 503, "Torna-ho a provar"),
        (401, KEY.encode(), 422, "Garmin ha rebutjat la clau"),
        (403, b"denegat", 422, "Garmin ha rebutjat la clau"),
        (429, b"limit", 503, "Torna-ho a provar"),
        (500, b"error", 503, "Torna-ho a provar"),
        (302, b"", 503, "Torna-ho a provar"),
        (None, b"", 503, "Torna-ho a provar"),
    ],
)
def test_official_exchange(logged, secret, monkeypatch, caplog, upstream_status, body, expected, message):
    assert logged.post("/api/garmin", json={"key": KEY}).status_code == 201
    connection = MagicMock()
    factory = MagicMock(return_value=connection)
    monkeypatch.setattr(garmin, "HTTPSConnection", factory)
    if upstream_status is None:
        connection.getresponse.side_effect = TimeoutError(KEY)
    else:
        response = connection.getresponse.return_value.__enter__.return_value
        response.status = upstream_status
        response.read.return_value = body
    result = logged.post("/api/garmin/test")
    assert result.status_code == expected
    assert message in result.text
    factory.assert_called_once_with("personal.connectapi.garmin.com", timeout=8)
    connection.request.assert_called_once_with(
        "POST", "/personalapitoken-service/personal-api/personal-api-key/token",
        headers={"Authorization": f"ApiKey {KEY}", "Accept": "*/*"},
    )
    assert KEY not in result.text and KEY not in caplog.text
    assert TOKEN.decode() not in result.text and TOKEN.decode() not in caplog.text
    with SessionLocal() as db:
        assert secret.decrypt(db.scalar(select(GarminCredential.encrypted_key))).decode() == KEY
