from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.accounts import create_account
from app.db import Account, Attachment, Receipt, SessionLocal, Space, Training, Weight
from app.main import app
from app.security import hasher
from test_api import doc, post, preview

PASSWORD = "ContrasenyaFicticia123!"
NEW_PASSWORD = "NovaContrasenyaFicticia!"
PROFILE = {
    "first_name": "Persona",
    "last_name": "Fictícia",
    "height_cm": 175,
    "initial_weight_kg": 74,
}
DAY = "2026-10-15"
CSV = b"temps,pulsacions\n0,100\n"


def login(stack, username, password=PASSWORD, expected=200):
    client = stack.enter_context(
        TestClient(app, headers={"Origin": "http://testserver"})
    )
    response = client.post(
        "/api/login", json={"username": username, "password": password}
    )
    assert response.status_code == expected, response.text
    if expected == 200:
        client.headers["X-CSRF-Token"] = response.json()["csrf"]
        assert client.get("/api/me").json()["role"] == response.json()["role"]
    return client


def admin(stack, name="admin-proves"):
    with SessionLocal.begin() as db:
        account = create_account(db, "admin", name, hasher.hash(PASSWORD))
        identifier = account.id
    return login(stack, name), identifier


def add(admin_client, username, role="athlete", athletes=()):
    response = admin_client.post(
        "/api/users",
        json={
            "username": username,
            "role": role,
            "password": PASSWORD,
            "athlete_ids": list(athletes),
        },
    )
    assert response.status_code == 201, response.text
    result = response.json()
    assert "password" not in result and "password_hash" not in result
    return result


def edit(admin_client, user, **changes):
    body = {key: user[key] for key in ("username", "role", "athlete_ids", "revision")}
    return admin_client.put(f"/api/users/{user['id']}", json={**body, **changes})


def remove(admin_client, user):
    return admin_client.delete(
        f"/api/users/{user['id']}", params={"revision": user["revision"]}
    )


def athlete_sessions(client):
    return [entry["document"]["id"] for entry in client.get("/api/workouts").json()]


def sample_snapshot(client):
    profile = client.get("/api/sport-profile").json()
    workouts = client.get("/api/workouts").json()
    weights = client.get("/api/weights").json()
    files = [a["id"] for w in workouts for a in w["attachments"]]
    statistics = client.get("/api/statistics").json()
    assert (
        profile["initialized"]
        and len(workouts) == 6 and len(weights) == 3
        and len(files) == 1
    )
    assert statistics["volume"]["sessions"] == 6
    assert statistics["treadmill"]["volume"]["sessions"] == 4
    for kind in ("treadmill", "strength"):
        assert {bool(w["document"]["plan"]) for w in workouts if w["document"]["modality"] == kind} == {True, False}
    attachment = client.get(f"/api/attachments/{files[0]}")
    assert attachment.status_code == 200
    return profile, workouts, weights, attachment.content


def assert_read_only(client, session_id, **params):
    for method, path, body in (
        ("PUT", "/api/me", PROFILE),
        ("PUT", f"/api/workouts/{session_id}/plan", {"revision": 1, "plan": None}),
        ("POST", f"/api/workouts/{session_id}/refresh", None),
        (
            "PUT",
            "/api/password",
            {"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        ),
        ("POST", "/api/weights", {"id": "test", "date": DAY, "kg": 72}),
        ("DELETE", "/api/weights/initial-profile", None),
        ("POST", "/api/workouts/preview", None),
        ("POST", "/api/workouts", None),
        ("DELETE", f"/api/workouts/{session_id}", None),
    ):
        response = client.request(
            method,
            path,
            json=body,
            params={
                **params,
                **({"revision": 1} if path == f"/api/workouts/{session_id}" or path.endswith("/refresh") else {}),
            },
        )
        assert response.status_code == 403, (path, response.text)


def test_two_athletes_share_identifiers_and_blobs_without_sharing_data(logged):
    with ExitStack() as stack:
        administrator, _ = admin(stack)
        athlete_b = add(administrator, "atleta-b")
        b = login(stack, "atleta-b")
        assert logged.put("/api/me", json=PROFILE).status_code == 200
        assert (
            b.put("/api/me", json={**PROFILE, "initial_weight_kg": 82}).status_code
            == 200
        )
        assert logged.get("/api/weights").json()[0]["kg"] == 74
        assert b.get("/api/weights").json()[0]["kg"] == 82

        shared = {**doc("compartida"), "garmin_id": "garmin-compartit"}
        files = [("files", ("dades.csv", CSV, "text/csv"))]
        first = post(
            logged, shared, imported=True, request_id="same-operation", files=files
        ).json()
        assert preview(b, shared).json()["revision"] == 0
        second = post(
            b, shared, imported=True, request_id="same-operation", files=files
        ).json()
        a_file, b_file = first["attachments"][0], second["attachments"][0]
        assert a_file["sha256"] == b_file["sha256"] and a_file["id"] != b_file["id"]
        assert post(logged, doc("nomes-a")).status_code == 200
        assert post(b, doc("nomes-b")).status_code == 200
        assert set(athlete_sessions(logged)) == {"compartida", "nomes-a"}
        assert set(athlete_sessions(b)) == {"compartida", "nomes-b"}
        for path in (
            "/api/sport-profile",
            "/api/weights",
            "/api/workouts",
            "/api/statistics",
            "/api/workouts/compartida",
            "/api/workouts/compartida/export",
            "/api/compare",
            f"/api/attachments/{b_file['id']}",
            "/api/export",
        ):
            params = {"athlete_id": athlete_b["id"]}
            if path == "/api/compare":
                params.update(first="compartida", second="nomes-a")
            assert logged.get(path, params=params).status_code == 404, path
        assert logged.get(f"/api/attachments/{b_file['id']}").status_code == 404
        assert b.get("/api/compare?first=compartida&second=nomes-a").status_code == 404
        assert (
            logged.get("/api/compare?first=compartida&second=nomes-a").status_code
            == 200
        )
        assert (
            logged.get("/api/workouts", params={"day": DAY}).json()[0]["document"]["id"]
            != "nomes-b"
        )
        stats = logged.get("/api/statistics", params={"start": DAY, "end": DAY}).json()
        assert stats["volume"]["sessions"] == 2
        assert "nomes-b" not in logged.get("/api/export?format=csv").text
        assert {
            item["id"]
            for item in logged.get("/api/export?format=json").json()["sessions"]
        } == {"compartida", "nomes-a"}
        assert (
            logged.delete(
                "/api/workouts/compartida",
                params={
                    "revision": 1,
                    "athlete_id": athlete_b["id"],
                },
            ).status_code
            == 404
        )
        assert (
            b.delete("/api/workouts/nomes-b", params={"revision": 1}).status_code == 200
        )
        assert b.get("/api/workouts/compartida").status_code == 200
        assert logged.get("/api/workouts/nomes-a").status_code == 200

        coach = add(administrator, "entrenador-baixa", "coach", (athlete_b["id"],))
        coach_client = login(stack, coach["username"])
        with SessionLocal() as db:
            space = db.get(Account, athlete_b["id"]).space_id
        athlete_b = next(
            user for user in administrator.get("/api/users").json()
            if user["id"] == athlete_b["id"]
        )
        assert remove(administrator, athlete_b).status_code == 200
        assert b.get("/api/me").status_code == 401
        assert coach_client.get("/api/me").json()["athletes"] == []
        assert logged.get(f"/api/attachments/{a_file['id']}").content == CSV
        with SessionLocal() as db:
            assert db.get(Space, space) is None
            for table in (Weight, Training, Receipt, Attachment):
                assert db.scalar(select(table).where(table.space_id == space)) is None


def test_coach_assignments_revocation_and_role_changes(logged):
    with ExitStack() as stack:
        administrator, _ = admin(stack)
        a = next(
            a
            for a in administrator.get("/api/users").json()
            if a["username"] == "prova"
        )
        b = add(administrator, "atleta-b")
        coach = add(administrator, "entrenador", "coach", (a["id"],))
        other = add(administrator, "altre-entrenador", "coach", (a["id"],))
        c = login(stack, coach["username"])
        c2 = login(stack, other["username"])
        assert logged.put("/api/me", json=PROFILE).status_code == 200
        row = post(
            logged, doc(), files=[("files", ("gràfic.csv", CSV, "text/csv"))]
        ).json()
        aid = row["attachments"][0]["id"]
        endpoint = f"/api/attachments/{aid}"
        scope_a, scope_b = {"athlete_id": a["id"]}, {"athlete_id": b["id"]}
        assert c.get("/api/workouts", params=scope_a).json() == [row]
        assert c.get("/api/me").json()["username"] == coach["username"]
        assert c.get("/api/workouts", params=scope_b).status_code == 404
        assert c.get("/api/workouts").status_code == 404
        assert c.get(endpoint, params=scope_a).content == CSV
        assert c2.get(endpoint, params=scope_a).content == CSV
        assert (
            "synthetic-1"
            in c.get(
                "/api/export", params={**scope_a, "format": "csv", "day": DAY}
            ).text
        )
        assert (
            "synthetic-1"
            not in c.get(
                "/api/export", params={**scope_a, "format": "csv", "day": "2026-10-16"}
            ).text
        )
        assert_read_only(c, "synthetic-1", **scope_a)
        assert (
            c.post(
                "/api/users",
                json={"username": "no", "password": PASSWORD, "role": "guest"},
            ).status_code
            == 403
        )
        assert (
            edit(administrator, coach, athlete_ids=[a["id"], b["id"]]).status_code
            == 200
        )
        assert edit(administrator, coach, athlete_ids=[]).status_code == 409
        coach = next(
            u for u in administrator.get("/api/users").json() if u["id"] == coach["id"]
        )
        assert c.get("/api/workouts", params=scope_b).json() == []
        assert (
            edit(
                administrator,
                coach,
                username="canvi-invalid",
                athlete_ids=[coach["id"]],
            ).status_code
            == 422
        )
        assert c.get("/api/me").json()["username"] == "entrenador"
        assert edit(administrator, coach, athlete_ids=[b["id"]]).status_code == 200
        for path in (
            "/api/workouts/synthetic-1",
            "/api/workouts/synthetic-1/export",
            "/api/export",
            endpoint,
        ):
            response = c.get(path, params=scope_a)
            assert (
                response.status_code == 404
                and response.json()["detail"] == "No s’ha trobat l’espai esportiu."
            )
        assert c2.get(endpoint, params=scope_a).status_code == 200

        a = next(
            user for user in administrator.get("/api/users").json()
            if user["id"] == a["id"]
        )
        changed = edit(administrator, a, role="coach", athlete_ids=[b["id"]])
        assert changed.status_code == 200, changed.text
        assert logged.get("/api/me").json()["role"] == "coach"
        assert c2.get("/api/me").json()["athletes"] == []
        assert c2.get(endpoint, params=scope_a).status_code == 404
        assert logged.get("/api/workouts", params=scope_b).status_code == 200
        back = edit(administrator, changed.json(), role="athlete", athlete_ids=[])
        assert back.status_code == 200, back.text
        assert logged.get("/api/me").json()["last_weight"]["kg"] == 74
        assert logged.get(endpoint).content == CSV
        assert c2.get("/api/workouts", params=scope_a).status_code == 404
        assert back.json()["athlete_ids"] == []


@pytest.mark.parametrize("retire_athlete", ["role", "delete"])
def test_withdrawing_athlete_assignments_invalidates_stale_coach_edits(retire_athlete):
    with ExitStack() as stack:
        administrator, _ = admin(stack)
        other_admin, _ = admin(stack, "admin-segon")
        athlete = add(administrator, "atleta-retirat")
        remaining = add(administrator, "atleta-actiu")
        coach = add(
            administrator, "entrenador", "coach", (athlete["id"], remaining["id"])
        )
        second_coach = add(administrator, "segon-entrenador", "coach", (athlete["id"],))
        unaffected = add(administrator, "sense-canvis", "coach", (remaining["id"],))

        if retire_athlete == "role":
            changed = edit(other_admin, athlete, role="coach")
            assert changed.status_code == 200, changed.text
            restored = edit(other_admin, changed.json(), role="athlete")
            assert restored.status_code == 200, restored.text
        else:
            assert remove(other_admin, athlete).status_code == 200

        stale = edit(administrator, coach, username="canvi-antic")
        assert stale.status_code == 409, stale.text
        assert "Recarrega el llistat" in stale.json()["detail"]
        rows = {row["id"]: row for row in administrator.get("/api/users").json()}
        assert rows[coach["id"]] == {
            **coach,
            "revision": coach["revision"] + 1,
            "athlete_ids": [remaining["id"]],
        }
        assert rows[second_coach["id"]] == {
            **second_coach,
            "revision": second_coach["revision"] + 1,
            "athlete_ids": [],
        }
        assert rows[unaffected["id"]] == unaffected
        assert (
            edit(administrator, rows[coach["id"]], username="canvi-revisat").status_code
            == 200
        )


@pytest.mark.parametrize("role", ["athlete", "coach", "guest"])
def test_admin_edits_managed_user_name(role):
    with ExitStack() as stack:
        administrator, _ = admin(stack)
        user = add(administrator, "compte-fictici", role)
        response = edit(administrator, user, first_name="  Nom  ", last_name=" Cognoms ")
        assert response.status_code == 200, response.text
        updated = response.json()
        assert updated["first_name"] == "Nom"
        assert updated["last_name"] == "Cognoms"
        assert updated["role"] == role
        assert updated["revision"] == user["revision"] + 1
        assert updated in administrator.get("/api/users").json()


def test_profile_name_change_invalidates_stale_admin_edit(logged):
    with ExitStack() as stack:
        administrator, _ = admin(stack)
        assert logged.put("/api/me", json=PROFILE).status_code == 200
        stale = next(
            user for user in administrator.get("/api/users").json()
            if user["username"] == "prova"
        )
        # L’alçada i els espais sobrants no canvien les dades que edita el tauler.
        height_only = {**PROFILE, "first_name": f" {PROFILE['first_name']} ", "height_cm": 176}
        assert logged.put("/api/me", json=height_only).status_code == 200
        assert stale in administrator.get("/api/users").json()

        assert logged.put("/api/me", json={**height_only, "last_name": "Actualitzat"}).status_code == 200
        conflict = edit(
            administrator, stale, username="nom-nou",
            first_name=stale["first_name"], last_name=stale["last_name"],
        )
        assert conflict.status_code == 409, conflict.text
        assert "Recarrega el llistat" in conflict.json()["detail"]
        fresh = next(
            user for user in administrator.get("/api/users").json()
            if user["id"] == stale["id"]
        )
        assert fresh == {**stale, "last_name": "Actualitzat", "revision": stale["revision"] + 1}
        saved = edit(administrator, fresh, username="nom-nou")
        assert saved.status_code == 200, saved.text
        assert saved.json()["last_name"] == "Actualitzat"


def test_concurrent_guest_and_persistent_sample():
    with ExitStack() as stack:
        first, _ = admin(stack)
        second, _ = admin(stack, "admin-dos")
        with SessionLocal() as db:
            sample = db.scalar(select(Space).where(Space.sample == "demo"))
            space = sample.id

        def create(client, name):
            return client.post(
                "/api/users",
                json={"username": name, "role": "guest", "password": PASSWORD},
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = [
                future.result()
                for future in (
                    pool.submit(create, first, "guest-a"),
                    pool.submit(create, second, "guest-b"),
                )
            ]
        assert sorted(r.status_code for r in responses) == [201, 409]
        guest = next(r.json() for r in responses if r.status_code == 201)
        g = login(stack, guest["username"])
        original = sample_snapshot(g)
        assert_read_only(g, "mostra-3")
        assert_read_only(g, "garmin-80001")
        for identifier in ("garmin-80001", "garmin-80002"):
            path = f"/api/workouts/{identifier}/garmin"
            assert g.get(path).json()["origin"] == "demo"
            for fmt in ("json", "fit", "zip"):
                assert g.get(path + "/export?format=" + fmt).status_code == 200
        points = g.get("/api/statistics").json()["sport_evolution"]
        example = next(p for p in points if p["id"] == "garmin-80001")
        assert example["metrics"]["run_m"] == 1320
        assert example["metrics"]["walk_s"] == 300
        assert example["metrics"]["pace_avg_s_km"] == 500
        assert example["metrics"]["zone_5_s"] == 0
        assert g.get("/api/users").status_code == 403
        assert (
            g.get("/api/sport-profile", params={"athlete_id": guest["id"]}).status_code
            == 404
        )
        assert "mostra-3" in g.get("/api/export").text
        assert edit(first, guest, role="athlete").status_code == 422
        updated = edit(first, guest, username="mostra-nova", password=NEW_PASSWORD)
        assert updated.status_code == 200, updated.text
        assert g.get("/api/me").status_code == 401
        g2 = login(stack, "mostra-nova", NEW_PASSWORD)
        assert sample_snapshot(g2) == original
        assert remove(first, updated.json()).status_code == 200
        assert g2.get("/api/me").status_code == 401
        recreated = add(first, "guest-nou", "guest")
        assert recreated["id"] != guest["id"]
        new_guest = login(stack, "guest-nou")
        assert sample_snapshot(new_guest) == original
        assert new_guest.post("/api/logout").status_code == 200
        assert new_guest.get("/api/me").status_code == 401
        with SessionLocal() as db:
            assert list(db.scalars(select(Space.id).where(Space.sample == "demo"))) == [
                space
            ]


def test_admin_boundaries_and_password_reset_isolated(logged):
    with ExitStack() as stack:
        administrator, admin_id = admin(stack)
        assert all(
            u["role"] != "admin" and "height_cm" not in u
            for u in administrator.get("/api/users").json()
        )
        athlete = next(
            u
            for u in administrator.get("/api/users").json()
            if u["username"] == "prova"
        )
        assert (
            administrator.post(
                "/api/users",
                json={"username": "privilegi", "role": "admin", "password": PASSWORD},
            ).status_code
            == 422
        )
        assert edit(administrator, athlete, role="admin").status_code == 422
        assert (
            edit(
                administrator, {**athlete, "id": admin_id}, password=NEW_PASSWORD
            ).status_code
            == 404
        )
        assert remove(administrator, {**athlete, "id": admin_id}).status_code == 404
        assert administrator.get("/api/sport-profile").status_code == 403
        assert (
            administrator.get(
                "/api/statistics", params={"athlete_id": athlete["id"]}
            ).status_code
            == 403
        )
        assert administrator.get("/api/export").status_code == 403
        assert logged.get("/api/users").status_code == 403
        assert edit(administrator, athlete, password=NEW_PASSWORD).status_code == 200
        assert logged.get("/api/me").status_code == 401
        assert administrator.get("/api/me").status_code == 200
        login(stack, "prova", expected=401)
        login(stack, "prova", NEW_PASSWORD)
