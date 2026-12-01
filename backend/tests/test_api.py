import csv
import io
import json
import uuid
from datetime import date, timedelta
from PIL import Image
from sqlalchemy import select, func
from app.db import Account, SessionLocal, Training, Attachment
from app.domain import Workout, compare, activity_summary
from app.stats import statistics


def doc(identifier="synthetic-1"):
    return {
        "schema_version": 1,
        "id": identifier,
        "local_date": "2026-10-15",
        "plan": {
            "objective": "Prova fictícia de límit",
            "targets": {
                "duration_s": {"kind": "max", "value": 1800},
                "hr_avg_bpm": {"kind": "range", "min": 120, "max": 150},
            },
        },
        "resultado": {
            "metrics": {
                "duration_s": {"value": 1800, "source": "garmin"},
                "distance_m": {"value": 3000, "source": "garmin"},
                "hr_avg_bpm": {"value": 140, "source": "garmin"},
            },
            "segments": [
                {
                    "id": "a",
                    "start_s": 0,
                    "end_s": 300,
                    "activity": "walk",
                    "source": "user",
                },
                {
                    "id": "b",
                    "start_s": 300,
                    "end_s": 600,
                    "activity": "run",
                    "source": "user",
                },
                {
                    "id": "c",
                    "start_s": 600,
                    "end_s": 900,
                    "activity": "run",
                    "source": "user",
                },
                {
                    "id": "d",
                    "start_s": 900,
                    "end_s": 1800,
                    "activity": "walk",
                    "source": "user",
                },
            ],
        },
    }


def post(c, d, revision=0, request_id=None, files=None, imported=False, removed="[]"):
    return c.post(
        "/api/workouts",
        data={
            "document": json.dumps(d),
            "request_id": request_id or uuid.uuid4().hex,
            "expected_revision": str(revision),
            "imported": str(imported).lower(),
            "removed": removed,
        },
        files=files,
    )


def preview(c, d, files=None, revision=None):
    data = {"document": json.dumps(d)}
    if revision is not None:
        data["expected_revision"] = str(revision)
    return c.post("/api/workouts/preview", data=data, files=files)


def png():
    b = io.BytesIO()
    Image.new("RGB", (10, 10), "green").save(b, "PNG")
    return b.getvalue()


def test_auth_gates(client):
    for path in [
        "/api/me",
        "/api/workouts",
        "/api/statistics",
        "/api/export",
        "/api/docs",
        "/api/openapi.json",
        "/api/attachments/unknown",
        "/api/weights",
        "/api/workouts/id/export",
    ]:
        assert client.get(path).status_code == 401, path
    assert client.get("/api/missing").json()["detail"] == "No s’ha trobat el recurs."


def test_login_origin_csrf_cookie_and_logout(client):
    assert (
        client.post(
            "/api/login",
            json={"username": "prova", "password": "ContrasenyaFicticia123!"},
        ).status_code
        == 403
    )
    client.headers["Origin"] = "http://testserver"
    r = client.post(
        "/api/login", json={"username": "prova", "password": "ContrasenyaFicticia123!"}
    )
    assert (
        "HttpOnly" in r.headers["set-cookie"]
        and "SameSite=strict" in r.headers["set-cookie"]
    )
    assert client.post("/api/logout").status_code == 403
    client.headers["X-CSRF-Token"] = r.json()["csrf"]
    assert client.post("/api/logout").status_code == 200
    assert client.get("/api/me").status_code == 401


def test_login_rate_limit(client):
    client.headers["Origin"] = "http://testserver"
    for _ in range(5):
        assert (
            client.post(
                "/api/login", json={"username": "prova", "password": "incorrecta"}
            ).status_code
            == 401
        )
    assert (
        client.post(
            "/api/login", json={"username": "prova", "password": "incorrecta"}
        ).status_code
        == 429
    )


def test_initial_profile_atomic_idempotent_and_password(logged):
    profile = {
        "first_name": "Usuari",
        "last_name": "Fictici",
        "height_cm": 175,
        "initial_weight_kg": 72,
        "date": "2026-10-01",
    }
    assert (
        logged.put("/api/me", json={**profile, "initial_weight_kg": None}).status_code
        == 422
    )
    for _ in range(2):
        assert logged.put("/api/me", json=profile).status_code == 200
    assert len(logged.get("/api/weights").json()) == 1
    assert logged.get("/api/me").json()["initialized"]
    w = {"id": "weight-test", "date": "2026-10-02", "kg": 71.5}
    for _ in range(2):
        assert logged.post("/api/weights", json=w).status_code == 200
    assert len(logged.get("/api/weights").json()) == 2
    assert (
        logged.put(
            "/api/password",
            json={"current_password": "incorrecta", "new_password": "NovaFicticia123!"},
        ).status_code
        == 422
    )
    assert (
        logged.put(
            "/api/password",
            json={
                "current_password": "ContrasenyaFicticia123!",
                "new_password": "NovaFicticia123!",
            },
        ).status_code
        == 200
    )
    assert logged.get("/api/me").status_code == 401


def test_same_day_weights_follow_creation_order_after_corrections(logged):
    day = date.today().isoformat()
    assert (
        logged.put(
            "/api/me",
            json={
                "first_name": "Usuari",
                "last_name": "Fictici",
                "height_cm": 175,
                "initial_weight_kg": 74,
                "date": day,
            },
        ).status_code
        == 200
    )
    new = {"id": "a-first-alphabetically", "date": day, "kg": 73}
    assert logged.post("/api/weights", json=new).status_code == 200
    assert logged.get("/api/me").json()["last_weight"] == new
    assert [w["kg"] for w in logged.get("/api/weights").json()] == [74, 73]
    url = f"/api/statistics?start={day}&end={day}"
    stats = logged.get(url).json()
    assert [w["kg"] for w in stats["weights"]] == [74, 73]
    assert stats["weight_change_kg"] == -1

    assert (
        logged.post(
            "/api/weights",
            json={
                "id": "initial-profile",
                "date": day,
                "kg": 74.5,
            },
        ).status_code
        == 200
    )
    assert logged.get("/api/me").json()["last_weight"] == new
    assert logged.get(url).json()["weight_change_kg"] == -1.5


def test_manual_preview_rejects_a_stale_snapshot(logged):
    original = doc()
    assert post(logged, original).status_code == 200
    assert preview(logged, original, revision=1).json()["revision"] == 1
    corrected = {**original, "plan": {**original["plan"], "objective": "Canvi recent"}}
    assert post(logged, corrected, revision=1).json()["revision"] == 2
    conflict = preview(logged, original, revision=1)
    assert conflict.status_code == 409 and "Recarrega-la" in conflict.json()["detail"]
    assert post(logged, original, revision=1).status_code == 409
    partial = {"id": original["id"], "resultado": {"observations": "Nota nova"}}
    assert preview(logged, partial).json()["revision"] == 2
    assert (
        post(logged, partial, revision=2).json()["document"]["plan"]["objective"]
        == "Canvi recent"
    )


def test_preview_no_write_and_atomic_commit(logged):
    d = doc()
    files = [
        ("files", ("captura.png", png(), "image/png")),
        ("files", ("voltes.csv", b"temps,distancia\n60,100", "text/csv")),
    ]
    p = preview(logged, d, files)
    assert p.status_code == 200, p.text
    assert logged.get("/api/workouts").json() == []
    r = post(logged, d, files=files, imported=True)
    assert r.status_code == 200, r.text
    data = r.json()
    assert len(data["attachments"]) == 3
    assert data["comparisons"]["duration_s"]["status"] == "favorable"
    assert data["activity"]["longest_run_s"] == 600
    for a in data["attachments"]:
        downloaded = logged.get("/api/attachments/" + a["id"])
        assert (
            downloaded.status_code == 200
            and "attachment" in downloaded.headers["content-disposition"]
        )
    original = next(a for a in data["attachments"] if a["role"] == "original")
    assert (
        logged.get("/api/attachments/" + original["id"]).content
        == json.dumps(d).encode()
    )


def test_retries_and_partial_correction(logged):
    d = doc()
    rid = uuid.uuid4().hex
    r = post(logged, d, request_id=rid, imported=True)
    assert r.status_code == 200, r.text
    again = post(logged, d, request_id=rid, imported=True)
    assert again.json() == r.json()
    assert post(logged, {**d, "status": "partial"}, request_id=rid).status_code == 409
    patch = {
        "id": d["id"],
        "resultado": {"metrics": {"duration_s": {"value": 1900, "source": "user"}}},
    }
    p = preview(logged, patch)
    assert p.status_code == 200, p.text
    assert p.json()["changes"]
    updated = post(logged, patch, revision=p.json()["revision"])
    assert updated.status_code == 200, updated.text
    assert updated.json()["document"]["plan"]["objective"] == d["plan"]["objective"]
    assert updated.json()["comparisons"]["duration_s"]["status"] == "unfavorable"
    assert (
        updated.json()["document"]["resultado"]["metrics"]["distance_m"]["value"]
        == 3000
    )
    assert post(logged, patch, revision=1).status_code == 409
    null = post(
        logged,
        {"id": d["id"], "resultado": {"metrics": {"distance_m": None}}},
        revision=2,
    )
    assert (
        null.status_code == 200
        and null.json()["document"]["resultado"]["metrics"]["distance_m"] is None
    )
    assert len(logged.get("/api/workouts").json()) == 1


def test_repeat_import_new_operation_deduplicates_files(logged):
    r = post(logged, doc(), imported=True)
    r2 = post(logged, doc(), revision=r.json()["revision"], imported=True)
    assert r2.status_code == 200 and len(r2.json()["attachments"]) == 1
    assert len(logged.get("/api/workouts").json()) == 1


def test_external_id_and_duplicate_warning(logged):
    d = {**doc(), "garmin_id": "synthetic-garmin"}
    assert post(logged, d).status_code == 200
    p = preview(logged, {"id": "another", "garmin_id": "synthetic-garmin"})
    assert p.json()["document"]["id"] == d["id"] and p.json()["warnings"]
    p = preview(logged, doc("same-day"))
    assert any("mateixa data" in w for w in p.json()["warnings"])
    assert post(logged, doc("same-day")).status_code == 200


def test_bad_upload_and_validation_are_atomic(logged):
    for files in [
        [("files", ("unsafe.svg", b"<svg/>", "image/svg+xml"))],
        [("files", ("invalid.png", b"not image", "image/png"))],
        [("files", ("large.csv", b"x" * (10 * 1024 * 1024 + 1), "text/csv"))],
    ]:
        assert post(logged, doc(), files=files).status_code in [422, 413]
        assert logged.get("/api/workouts").json() == []
    bad = doc()
    bad["resultado"]["metrics"]["hr_max_bpm"] = {"value": 100}
    assert post(logged, bad).status_code == 422
    bad = doc()
    bad["resultado"]["segments"][1]["start_s"] = 200
    assert post(logged, bad).status_code == 422
    assert (
        post(
            logged,
            {
                "id": "future",
                "local_date": (date.today() + timedelta(days=1)).isoformat(),
            },
        ).status_code
        == 422
    )
    assert (
        post(logged, {"id": "bad", "local_date": "2026-01-01", "typo": 1}).status_code
        == 422
    )
    assert (
        post(
            logged,
            {
                "id": "bad",
                "local_date": "2026-01-01",
                "resultado": {"metrics": {"duration_s": {"value": float("nan")}}},
            },
        ).status_code
        == 422
    )


def test_sources_prioritize_garmin_except_incline(logged):
    d = {
        "id": "sources",
        "local_date": "2026-01-01",
        "resultado": {
            "metrics": {
                "distance_m": {
                    "value": 2000,
                    "source": "treadmill",
                    "alternatives": [{"value": 2100, "source": "garmin"}],
                },
                "incline_max_pct": {
                    "value": 1,
                    "source": "garmin",
                    "alternatives": [{"value": 3, "source": "treadmill"}],
                },
            }
        },
    }
    r = post(logged, d)
    assert r.status_code == 200, r.text
    metrics = r.json()["document"]["resultado"]["metrics"]
    assert (
        metrics["distance_m"]["value"] == 2100
        and metrics["incline_max_pct"]["value"] == 3
    )
    assert metrics["distance_m"]["alternatives"][0]["value"] == 2000
    assert "elevation_gain_m" not in metrics


def test_date_timezone_and_sample_validation(logged):
    d = {
        "id": "tz",
        "local_date": "2026-10-25",
        "local_time": "02:30",
        "timezone": "Europe/Madrid",
        "occurred_at": "2026-10-25T00:30:00Z",
    }
    assert post(logged, d).status_code == 200
    assert (
        post(logged, {**d, "id": "wrong", "local_date": "2026-10-24"}).status_code
        == 422
    )
    assert (
        post(
            logged, {**d, "id": "wrong", "occurred_at": "2026-10-25T00:30:00"}
        ).status_code
        == 422
    )
    d = doc()
    d["resultado"]["samples"] = {
        "hr_avg_bpm": [{"time_s": 3, "value": 120}, {"time_s": 2, "value": 130}]
    }
    assert post(logged, d).status_code == 422


def test_summary_missing_and_zero_are_distinct(logged):
    r = post(
        logged,
        {
            "id": "summary",
            "local_date": "2026-10-01",
            "resultado": {"metrics": {"distance_m": {"value": 0}}},
        },
    )
    assert r.status_code == 200, r.text
    a = r.json()["activity"]
    assert a["walk_s"] is None and a["longest_run_s"] is None and not a["complete"]
    d = Workout.model_validate(doc()).model_dump(mode="json")
    d["resultado"]["segments"] = [
        {
            "id": "walking",
            "start_s": 0,
            "end_s": 1800,
            "activity": "walk",
            "source": "user",
        }
    ]
    assert activity_summary(d)["run_s"] == 0
    d["resultado"]["segments"] = [
        {"id": "a", "start_s": 0, "end_s": 100, "activity": "run", "source": "user"},
        {"id": "b", "start_s": 120, "end_s": 220, "activity": "run", "source": "user"},
    ]
    assert (
        activity_summary(d)["longest_run_s"] == 100
        and not activity_summary(d)["complete"]
    )


def test_exports_filters_calendar_csv_injection_and_delete(logged):
    d = doc()
    d["plan"]["objective"] = '=HYPERLINK("fictici")'
    first = post(
        logged, d, files=[("files", ("evidence.csv", b"a,b\n1,2", "text/csv"))]
    ).json()
    assert post(logged, {**doc("later"), "local_date": "2026-10-20"}).status_code == 200
    assert len(logged.get("/api/workouts?day=2026-10-15").json()) == 1
    assert (
        len(logged.get("/api/export?format=json&start=2026-10-16").json()["sessions"])
        == 1
    )
    raw = logged.get("/api/workouts/synthetic-1/export?format=json").json()
    assert raw == first["document"]
    export = logged.get("/api/export?format=csv")
    assert "attachment" in export.headers["content-disposition"]
    rows = list(
        csv.reader(io.StringIO(export.content.decode("utf-8-sig")), delimiter=";")
    )
    assert "Identificador" in rows[0] and any(
        "'=HYPERLINK" in cell for row in rows for cell in row
    )
    assert logged.delete("/api/workouts/synthetic-1?revision=9").status_code == 409
    assert logged.delete("/api/workouts/synthetic-1?revision=1").status_code == 200
    assert (
        logged.get("/api/attachments/" + first["attachments"][0]["id"]).status_code
        == 404
    )
    assert len(logged.get("/api/workouts").json()) == 1


def test_attachment_removal_and_failed_revision(logged):
    r = post(
        logged, doc(), files=[("files", ("evidence.csv", b"a,b", "text/csv"))]
    ).json()
    aid = r["attachments"][0]["id"]
    assert (
        post(
            logged, {"id": r["document"]["id"]}, revision=9, removed=json.dumps([aid])
        ).status_code
        == 409
    )
    assert logged.get("/api/attachments/" + aid).status_code == 200
    response = post(
        logged, {"id": r["document"]["id"]}, revision=1, removed=json.dumps([aid])
    )
    assert response.status_code == 200
    assert (
        response.json()["attachments"] == []
        and logged.get("/api/attachments/" + aid).status_code == 404
    )


def test_statistics_coverage_weeks_weight_and_correction(logged):
    assert post(logged, doc()).status_code == 200
    assert (
        post(logged, {"id": "missing", "local_date": "2026-10-20"}).status_code == 200
    )
    for w in [
        {"id": "w1", "date": "2026-10-01", "kg": 70},
        {"id": "w2", "date": "2026-10-21", "kg": 69},
    ]:
        assert logged.post("/api/weights", json=w).status_code == 200
    s = logged.get("/api/statistics?start=2026-10-01&end=2026-10-31").json()
    assert s["volume"] == {
        "sessions": 2,
        "duration_s": 1800,
        "duration_s_coverage": 1,
        "distance_m": 3000,
        "distance_m_coverage": 1,
    }
    assert len(s["weekly"]) == 5 and any(x["sessions"] == 0 for x in s["weekly"])
    assert s["weight_change_kg"] == -1
    assert (
        post(
            logged,
            {
                "id": "synthetic-1",
                "resultado": {"metrics": {"distance_m": {"value": 4000}}},
            },
            revision=1,
        ).status_code
        == 200
    )
    assert (
        logged.get("/api/statistics?start=2026-10-01&end=2026-10-31").json()["volume"][
            "distance_m"
        ]
        == 4000
    )


def test_target_semantics_and_zero_reference():
    assert (
        compare(1900, {"kind": "max", "value": 1800, "rule": "match"})["status"]
        == "unfavorable"
    )
    assert (
        compare(1900, {"kind": "min", "value": 1800, "rule": "match"})["status"]
        == "favorable"
    )
    assert (
        compare(130, {"kind": "range", "min": 120, "max": 140, "rule": "match"})[
            "difference"
        ]
        == 0
    )
    assert (
        compare(110, {"kind": "range", "min": 120, "max": 140, "rule": "match"})[
            "difference"
        ]
        == -10
    )
    assert (
        compare(None, {"kind": "max", "value": 1800, "rule": "match"})["difference"]
        is None
    )
    s = statistics(
        [Workout.model_validate(doc()).model_dump(mode="json")],
        [],
        date(2026, 10, 1),
        date(2026, 10, 31),
        today=date(2026, 10, 26),
    )
    assert s["four_weeks"]["differences"]["sessions"] == {
        "absolute": 1,
        "percent": None,
    }


def test_heart_comparability():
    docs = []
    for i, (modality, speed) in enumerate(
        [
            ("treadmill", 6),
            ("treadmill", 6.2),
            ("treadmill", 8),
            ("outdoor", 6),
            ("outdoor", 6.2),
        ]
    ):
        d = doc(str(i))
        d["modality"] = modality
        d["resultado"]["segments"] = [
            {
                "id": "run",
                "start_s": 0,
                "end_s": 120,
                "activity": "run",
                "source": "user",
                "speed_kmh": speed,
                "incline_pct": 0,
                "hr_avg_bpm": 120 + i * 10,
            }
        ]
        if speed == 8:
            d["resultado"]["segments"].append(
                {
                    **d["resultado"]["segments"][0],
                    "id": "run2",
                    "start_s": 120,
                    "end_s": 240,
                }
            )
        docs.append(Workout.model_validate(d).model_dump(mode="json"))
    s = statistics(docs, [], date(2026, 10, 1), date(2026, 10, 31))
    assert [
        (g["modality"], g["count"], g["hr_avg_bpm"]) for g in s["heart_groups"]
    ] == [
        ("treadmill", 2, 125),
        ("outdoor", 2, 155),
    ]
    assert len(s["heart_descriptive"]) == 5


def test_comparison_computed_by_backend(logged):
    assert post(logged, doc()).status_code == 200
    second = doc("second")
    second["resultado"]["metrics"]["duration_s"]["value"] = 2000
    assert post(logged, second).status_code == 200
    r = logged.get("/api/compare?first=synthetic-1&second=second")
    assert r.status_code == 200 and r.json()["duration_s"]["difference"] == 200
    reverse = logged.get("/api/compare?first=second&second=synthetic-1")
    assert reverse.json()["duration_s"]["difference"] == -200
    assert r.json()["calories_kcal"]["difference"] is None


def test_openapi_contains_contract(logged):
    r = logged.get("/api/openapi.json")
    assert r.status_code == 200 and "Workout" in r.json()["components"]["schemas"]


def test_zero_reference_volume_and_known_gaps():
    d = Workout.model_validate(doc()).model_dump(mode="json")
    s = statistics(
        [d], [], date(2026, 10, 1), date(2026, 10, 31), today=date(2026, 10, 26)
    )
    assert s["four_weeks"]["differences"]["duration_s"] == {
        "absolute": 1800,
        "percent": None,
    }


def test_storage_failure_rolls_back_metadata(logged, monkeypatch):
    def failing(file):
        raise OSError("synthetic storage failure")

    monkeypatch.setattr("app.main.store_file", failing)
    try:
        post(logged, doc(), files=[("files", ("proof.csv", b"a,b", "text/csv"))])
    except OSError:
        pass  # TestClient propaga l’error del servidor després del rollback.
    with SessionLocal() as db:
        space = db.scalar(select(Account.space_id).where(Account.username == "prova"))
        assert db.scalar(select(func.count()).where(Training.space_id == space)) == 0
        assert db.scalar(select(func.count()).where(Attachment.space_id == space)) == 0


def test_reimport_retains_revision_if_unchanged(logged):
    first = post(logged, doc(), imported=True).json()
    second = post(logged, doc(), revision=first["revision"], imported=True).json()
    assert second["revision"] == first["revision"]


def test_multipart_parser_errors_are_catalan(logged):
    r = logged.post(
        "/api/workouts/preview",
        content=b"not multipart",
        headers={"Content-Type": "multipart/form-data"},
    )
    assert r.status_code == 400
    assert "No s’ha pogut interpretar" in r.json()["detail"]


def test_same_day_order_uses_optional_time(logged):
    for ident, time in [("a-late", "19:00"), ("z-early", "08:00")]:
        assert (
            post(
                logged, {"id": ident, "local_date": "2026-10-01", "local_time": time}
            ).status_code
            == 200
        )
    assert logged.get("/api/workouts").json()[0]["document"]["id"] == "a-late"
    assert (
        logged.get("/api/workouts?order=asc").json()[0]["document"]["id"] == "z-early"
    )
