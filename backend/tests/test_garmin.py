from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import date, datetime, timezone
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
    assert created.json()["available"] and created.json()["configured"]
    assert created.json()["expires_on"] is None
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
    status = logged.get("/api/garmin").json()
    assert not status["available"] and status["configured"]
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
            assert denied.patch("/api/garmin", json={"expires_on": "2027-01-01"}).status_code == 403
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


def test_validity_and_last_check(logged, secret, monkeypatch):
    monkeypatch.setattr(garmin, "local_date", lambda: date(2028, 3, 1))
    result = logged.post("/api/garmin", json={
        "key": KEY, "schedule": {"created_on": "2028-02-29", "validity": "year"},
    })
    assert result.status_code == 201
    assert result.json()["expires_on"] == "2029-02-28"
    assert result.json()["last_checked_at"] is None
    exchange = MagicMock()
    monkeypatch.setattr(garmin, "exchange", exchange)
    monkeypatch.setattr(garmin, "now", lambda: datetime(2028, 3, 1, 13, 30))
    tested = logged.post("/api/garmin/test")
    assert tested.status_code == 200
    exchange.assert_called_once_with(KEY)
    checked = tested.json()["last_checked_at"]
    assert datetime.fromisoformat(checked) == datetime(2028, 3, 1, 13, 30, tzinfo=timezone.utc)
    assert logged.get("/api/garmin").json()["last_checked_at"] == checked
    exchange.side_effect = lambda key: garmin.fail(503, "Incidència temporal de prova.")
    assert logged.post("/api/garmin/test").status_code == 503
    assert logged.get("/api/garmin").json()["last_checked_at"] == checked
    for expiry, days in [("2028-04-01", 31), ("2028-03-31", 30), ("2028-03-01", 0), ("2028-02-29", -1)]:
        updated = logged.patch("/api/garmin", json={"expires_on": expiry})
        assert updated.status_code == 200
        assert updated.json()["days_remaining"] == days
        assert updated.json()["created_on"] is None
        assert updated.json()["last_checked_at"] == checked
    assert logged.patch("/api/garmin", json={"created_on": "2028-03-02", "validity": "30"}).status_code == 422
    assert logged.patch("/api/garmin", json={"expires_on": "2028-05-01", "key": NEXT_KEY}).status_code == 422
    with SessionLocal() as db:
        assert secret.decrypt(db.scalar(select(GarminCredential.encrypted_key))).decode() == KEY


def test_recent_activities_filters_only_linked_activities_of_current_athlete(logged, secret, monkeypatch):
    with ExitStack() as stack:
        administrator, _ = admin(stack)
        owner = logged.get("/api/me").json()["id"]
        add(administrator, "entrenador", "coach", (owner,))
        add(administrator, "altra-persona")
        coach = login(stack, "entrenador")
        other = login(stack, "altra-persona")
        assert post(logged, {**doc("vinculada"), "garmin_id": "11"}).status_code == 200
        assert post(logged, doc("manual")).status_code == 200
        assert post(other, {**doc("aliena"), "garmin_id": "13"}).status_code == 200
        assert logged.post("/api/garmin", json={"key": KEY}).status_code == 201
        exchange = MagicMock(return_value=TOKEN.decode())
        monkeypatch.setattr(garmin, "exchange", exchange)

        def activity(activity_id, kind, day):
            return {
                "activityId": activity_id,
                "activityType": {"typeKey": kind, "parentTypeId": 1},
                "activityName": f"Sessió {activity_id}",
                "startTimeLocal": f"2026-12-{day} 08:15:00",
                "startTimeGMT": f"2026-12-{day} 07:15:00",
                "duration": 1200.5,
                "distance": 1234.5,
                "userProfileId": 456,
            }

        upstream = MagicMock(return_value=[
            activity(12, "treadmill_running", "04"),
            activity(11, "treadmill_walking", "05"),
            activity(14, "running", "07"),
            activity(13, "strength_training", "06"),
        ])
        monkeypatch.setattr(garmin, "fetch_activities", upstream)
        before = logged.get("/api/workouts").json()
        assert coach.get("/api/garmin/activities", params={"athlete_id": owner}).status_code == 403
        assert other.get("/api/garmin/activities").status_code == 409
        response = logged.get("/api/garmin/activities")
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert response.json() == {"activities": [
            {"id": "13", "category": "strength", "name": "Sessió 13",
             "started_local": "2026-12-06T08:15:00", "duration_s": 1200.5},
            {"id": "12", "category": "treadmill", "name": "Sessió 12",
             "started_local": "2026-12-04T08:15:00", "duration_s": 1200.5, "distance_m": 1234.5},
        ]}
        exchange.assert_called_once_with(KEY)
        upstream.assert_called_once_with(TOKEN.decode())
        assert logged.get("/api/workouts").json() == before


@pytest.mark.parametrize(("http_status", "body", "expected"), [
    (200, b"[]", 200), (200, b"{}", 503), (504, b"error", 503), (403, b"denegat", 422),
])
def test_activity_request_and_upstream_errors(logged, secret, monkeypatch, http_status, body, expected):
    assert logged.post("/api/garmin", json={"key": KEY}).status_code == 201
    monkeypatch.setattr(garmin, "exchange", lambda key: TOKEN.decode())
    connection = MagicMock()
    monkeypatch.setattr(garmin, "HTTPSConnection", MagicMock(return_value=connection))
    upstream = connection.getresponse.return_value.__enter__.return_value
    upstream.status = http_status
    upstream.read.return_value = body
    result = logged.get("/api/garmin/activities")
    assert result.status_code == expected
    if expected == 200:
        assert result.json() == {"activities": []}
    else:
        assert result.json()["detail"]
    connection.request.assert_called_once_with(
        "GET", "/activitylist-service/activities/search/activities?start=0&limit=30&sortOrder=desc",
        headers={"Authorization": f"Bearer {TOKEN.decode()}", "Accept": "application/json"},
    )
    assert TOKEN.decode() not in result.text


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
