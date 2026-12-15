import base64
import csv
import gzip
import hashlib
import io
import json
import struct
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from zipfile import ZipFile

import pytest
from garmin_fit_sdk import CrcCalculator
from sqlalchemy import delete, func, select

from app import garmin, garmin_import
from app.db import Assignment, GarminImport, SessionLocal, Training
from test_garmin import KEY, TOKEN, secret  # noqa: F401
from test_permissions import add, admin, login


def fit_fixture():
    # Dues definicions: el camp privat 135 alterna valor, buit i absència.
    fields = bytes([253, 4, 0x86, 3, 1, 0x02, 73, 4, 0x86, 5, 4, 0x86])
    definition = bytes([0x40, 0, 0, 20, 0, 5]) + fields + bytes([135, 1, 0x02])
    short = bytes([0x41, 0, 0, 20, 0, 4]) + fields
    messages = [definition, short]
    for i in range(25):
        local = int(i == 2)
        messages.append(struct.pack("<BIBII", local, 1150000000 + i, 108 + i,
                                    0 if i == 0 else 1700, i * 120))
        if not local:
            messages.append(bytes([255 if i == 1 else i]))
    content = b"".join(messages)
    header = struct.pack("<BBHI4s", 12, 0x20, 2100, len(content), b".FIT")
    full = header + content
    return full + struct.pack("<H", CrcCalculator.calculate_crc(full, 0, len(full)))


LISTING = {
    "activityId": 4312, "activityType": {"typeKey": "treadmill_running"},
    "activityName": "Cinta fictícia", "startTimeLocal": "2026-10-04 10:00:00",
    "duration": 25, "distance": 31, "averageHR": 110,
    "hrTimeInZone_1": 0, "observacio_sintetica": None,
}
DETAIL = {
    "activityId": 4312, "summaryDTO": {"duration": 25, "distance": 32, "averageHR": 115},
    "novetat": {"camp_fictici": 0},
}


@pytest.fixture
def upstream(logged, secret, monkeypatch):
    assert logged.post("/api/garmin", json={"key": KEY}).status_code == 201
    monkeypatch.setattr(garmin, "exchange", lambda _key: TOKEN.decode())
    monkeypatch.setattr(garmin, "fetch_activities", lambda _token: [LISTING])
    content = fit_fixture()
    bundle = io.BytesIO()
    with ZipFile(bundle, "w") as archive:
        archive.writestr("fictici.fit", content)
    failing = set()

    def source(path, token, name, limit):
        assert token == TOKEN.decode()
        if path in failing:
            garmin_import.source_failure(name)
        if path.endswith("/workouts"):
            return b"[ ]"
        if path.startswith("/download-service/"):
            return bundle.getvalue()
        return json.dumps(DETAIL).encode()

    monkeypatch.setattr(garmin_import, "fetch_source", source)
    return content, failing


def test_partial_retry_concurrent_and_offline(logged, upstream, caplog):
    content, failing = upstream
    action = "/api/garmin/activities/4312/import"
    pending = "/api/garmin/activities"
    failing.add("/activity-service/activity/4312/workouts")
    failure = logged.post(action, json={})
    assert failure.status_code == 502 and "entrenaments vinculats" in failure.text
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(GarminImport).where(GarminImport.training_id == "garmin-4312")) == 0
        assert db.scalar(select(func.count()).select_from(Training).where(Training.garmin_id == "4312")) == 0
    assert len(logged.get(pending).json()["activities"]) == 1
    failing.clear()
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(lambda _: logged.post(action, json={"manual_distance": True}), range(2)))
    assert [r.status_code for r in responses] == [200, 200]
    assert responses[0].json() == responses[1].json()
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(GarminImport).where(GarminImport.training_id == "garmin-4312")) == 1
        assert db.scalar(select(func.count()).select_from(Training).where(Training.garmin_id == "4312")) == 1
    detail = "/api/workouts/" + responses[0].json()["id"]
    path = detail + "/garmin"
    assert logged.get(pending).json()["activities"] == []
    assert logged.get(detail).json()["garmin_import"] is True
    assert logged.delete("/api/garmin").status_code == 200
    assert logged.post(action, json={}).json() == responses[0].json()
    shown = logged.get(path).json()
    assert shown["summary"]["distance_m"]["value"] == 32
    assert shown["sample_distance"] == 28.8
    assert shown["manual_distance"] is True
    assert shown["distance_calibration"] == "confirmed"
    assert shown["zones"][0]["duration"] == 0
    assert next(chart for chart in shown["charts"] if chart["title"] == "Velocitat estimada")["points"][0][1] == 0
    records = next(table for table in shown["tables"] if table["id"] == "fit:20")
    assert records["count"] == 25 and len(records["rows"]) == 20
    assert records["fields"]["135"]["id"] == 135 and records["fields"]["135"]["unit"] is None
    assert records["rows"][0]["135"] == 0 and records["rows"][1]["135"] is None
    assert "135" not in records["rows"][2]
    page = logged.get(path + "/table", params={"table": "fit:20", "page": 2}).json()
    assert len(page["rows"]) == 5
    response = logged.get(path + "/export")
    exported = response.json()
    assert exported["export_version"] == 2
    assert exported["summary"]["activity_id"] == "4312"
    assert exported["summary"]["metrics"]["distance_m"]["value"] == 32
    assert exported["summary"]["metrics"]["distance_m"]["unit"] == "m"
    assert exported["summary"]["last_record_distance"]["value"] == 28.8
    assert exported["categories"]["samples"][0]["count"] == 25
    assert exported["categories"]["samples"][0]["path"] == "fit.messages.20.rows[].values"
    assert set(exported["categories"]["samples"][0]["fields"]) == set(records["fields"])
    assert exported["sources"] == {"listing": LISTING, "detail": DETAIL, "workouts": []}
    assert exported["original_json"]["workouts"] == "[ ]"
    all_rows = exported["fit"]["messages"]["20"]["rows"]
    assert records["rows"] + page["rows"] == [row["values"] for row in all_rows]
    assert all_rows[1]["raw"]["enhanced_speed"] == 1700
    assert base64.b64decode(exported["fit_original_base64"]) == content
    downloaded = logged.get(path + "/export?format=fit").content
    assert hashlib.sha256(downloaded).digest() == hashlib.sha256(content).digest()
    csv_data = logged.get(path + "/export?format=csv&table=fit:20").text.lstrip("\ufeff")
    table = list(csv.reader(io.StringIO(csv_data), delimiter=";"))
    column = table[0].index('"135"')
    assert len(table) == 26 and [row[column] for row in table[1:4]] == ["0", "null", ""]
    assert records["originals"] + page["originals"] == all_rows
    definitions = next(table for table in shown["tables"] if table["id"] == "fit:definitions")
    assert {row["definition"]: row["fields"] for row in definitions["rows"]} == {
        key: value["fields"] for key, value in exported["fit"]["messages"]["20"]["definitions"].items()
    }
    indexed = {(item["table"], key) for category in exported["categories"].values()
               for item in category for key in item["fields"]}
    assert indexed == {(table["id"], key) for table in shown["tables"] for key in table["fields"]}
    assert "summaryDTO.distance" in next(item["fields"] for item in exported["categories"]["session"]
                                         if item["table"] == "detail:session")
    with ZipFile(io.BytesIO(logged.get(path + "/export?format=zip").content)) as archive:
        assert len(archive.namelist()) == len(shown["tables"])
        csv_name = next(name for name in archive.namelist() if name.endswith("-fit_20.csv"))
        assert archive.read(csv_name).decode("utf-8-sig") == csv_data
    assert KEY not in response.text and TOKEN.decode() not in response.text
    assert KEY not in caplog.text and TOKEN.decode() not in caplog.text


def test_import_archive_permissions_follow_assignment(logged, upstream):
    identifier = logged.post("/api/garmin/activities/4312/import", json={}).json()["id"]
    path = f"/api/workouts/{identifier}/garmin"
    athlete_id = logged.get("/api/me").json()["id"]
    with ExitStack() as stack:
        administrator, _ = admin(stack)
        add(administrator, "entrenador", "coach", (athlete_id,))
        add(administrator, "altra")
        coach = login(stack, "entrenador")
        other = login(stack, "altra")
        urls = [
            path, f"{path}/table?table=fit:20&page=2", f"{path}/export?format=fit",
            f"{path}/export?format=zip", f"{path}/export?format=json", f"{path}/export?format=csv&table=fit:20",
        ]
        for url in urls:
            assert other.get(url).status_code == 404
            assert coach.get(url + ("&" if "?" in url else "?") + f"athlete_id={athlete_id}").status_code == 200
        assert coach.post("/api/garmin/activities/4312/import", json={}).status_code == 403
        with SessionLocal.begin() as db:
            db.execute(delete(Assignment).where(Assignment.athlete_id == athlete_id))
        for url in urls:
            assert coach.get(url + ("&" if "?" in url else "?") + f"athlete_id={athlete_id}").status_code == 404


def test_zones_use_total_duration_and_preserve_unclassified_time():
    from app.garmin_view import heart_zones

    records = [{"reference_mesg": "session", "hr_zone_high_boundary": [90, 110, 125],
                "time_in_hr_zone": [8, 60, 0]}]
    zones = heart_zones({"hrTimeInZone_1": 60}, records, 100)
    assert [(z["index"], z["percent"]) for z in zones] == [(1, 60), (2, 0), (0, 8), (None, 32)]
    assert zones[0]["lower"] == 90 and zones[0]["upper"] == 110
    assert zones[-1]["source"] == "CardioLab"
    assert "percent" not in heart_zones({"hrTimeInZone_1": 0}, [], 0)[0]


def test_refresh_preserves_plan_and_rolls_back(logged, upstream, monkeypatch):
    _, failing = upstream
    path = "/api/workouts/garmin-4312"
    assert logged.post("/api/garmin/activities/4312/import", json={}).status_code == 200
    detail = path + "/garmin"
    imported = logged.get(detail).json()
    assert imported["distance_calibration"] == "unknown"
    assert imported["summary"]["distance_m"]["value"] == 32
    assert imported["sample_distance"] == 28.8
    # El valor fals dels arxius antics no acredita que no hi hagués calibratge.
    with SessionLocal.begin() as db:
        row = db.scalar(select(GarminImport).where(GarminImport.training_id == "garmin-4312"))
        data = json.loads(gzip.decompress(row.archive))
        assert data["manual_distance"] is None
        data["manual_distance"] = False
        row.archive = gzip.compress(json.dumps(data).encode())
    assert logged.get(detail).json()["distance_calibration"] == "unknown"
    plan = {"targets": {"distance_m": {"kind": "min", "value": 35}}}
    assert logged.put(path + "/plan", json={"revision": 1, "plan": plan}).status_code == 200
    before = logged.get(path).json()
    assert before["comparisons"]["distance_m"]["status"] == "unfavorable"
    failing.add("/activity-service/activity/4312/workouts")
    assert logged.post(path + "/refresh?revision=2").status_code == 502
    assert logged.get(path).json() == before
    failing.clear()
    monkeypatch.setitem(DETAIL["summaryDTO"], "distance", 36)
    assert logged.post(path + "/refresh?revision=2").status_code == 200
    after = logged.get(path).json()
    assert after["document"]["plan"] == before["document"]["plan"]
    assert after["comparisons"]["distance_m"]["status"] == "favorable"
    assert logged.post(path + "/refresh?revision=2").status_code == 409
    export = logged.get(path + "/garmin/export").json()
    assert export["workout"] == after["document"]
    assert export["summary"]["distance_calibration"] == "unknown"
    assert export["summary"]["last_record_distance"]["value"] == 28.8
    assert logged.post("/api/workouts/preview", data={"document": json.dumps(after["document"])}).status_code == 409


@pytest.mark.parametrize("running", [True, False])
def test_local_fit(logged, running):
    from app.demo import example_fit
    content = example_fit(1100000000, running)
    response = logged.post("/api/import-fit", files={"file": ("sample.fit", content)})
    assert response.status_code == 200, response.text
    path = "/api/workouts/" + response.json()["id"]
    entry = logged.get(path).json()
    assert entry["fit_import"] and not entry["garmin_import"]
    assert entry["document"]["modality"] == ("treadmill" if running else "strength")
    assert entry["document"]["resultado"]["metrics"]["duration_s"]["source"] == "fit"
    assert logged.get(path + "/garmin/export?format=fit").content == content
    assert logged.get(path + "/garmin").json()["origin"] == "fit"
    assert logged.post(path + "/refresh?revision=1").status_code == 404
    assert logged.post("/api/import-fit", files={"file": ("bad.fit", b"bad")}).status_code == 422


def test_pending_page_after_full_block(logged, upstream, monkeypatch):
    monkeypatch.setattr(garmin, "fetch_activities", lambda token, offset=0:
                        [LISTING] if offset else [{"activityId": i} for i in range(30)])
    assert logged.get("/api/garmin/activities").json() == {"activities": [], "next_offset": 30}
    page = logged.get("/api/garmin/activities?offset=30").json()
    assert page["activities"][0]["id"] == "4312" and "next_offset" not in page


def test_cadence_fraction_and_gaps():
    from app.garmin_view import charts_for, cadence_cycles
    rows = [{"timestamp": f"2025-01-01T10:00:0{i}Z", **fields} for i, fields in enumerate([
        {"cadence": 72, "fractional_cadence": .25}, {"cadence": 0}, {"fractional_cadence": .5},
    ])]
    curve = charts_for(rows, None)[0]
    assert curve["unit"] == "passos/min"
    assert curve["points"] == [[0, 144.5], [1, 0], [2, None]]
    assert rows[0]["cadence"] == 72
    assert cadence_cycles({"avg_cadence": 75, "avg_fractional_cadence": .125}, "avg_") == 75.125
    assert not charts_for(rows, None, running=False)


def test_plan_independent_and_filtered_export(logged):
    from app.demo import example_fit
    for i, running in enumerate([False, True, True]):
        content = example_fit(1100000000 + 86400*i, running)
        response = logged.post("/api/import-fit", files={"file": ("sample.fit", content)})
        path = "/api/workouts/" + response.json()["id"]
    original = logged.get(path).json()["document"]["resultado"]
    assert logged.put(path + "/plan", json={"revision": 1, "plan": {"targets": {"bad": None}}}).status_code == 422
    for revision, plan in enumerate([{"objective": "Primer"}, {"objective": "Segon"}, None], 1):
        assert logged.put(path + "/plan", json={"revision": revision, "plan": plan}).status_code == 200
        entry = logged.get(path).json()
        assert entry["document"]["resultado"] == original and entry["comparisons"] == {}
    params = {"modality": "treadmill", "order": "asc"}
    items = logged.get("/api/workouts", params=params).json()
    docs = logged.get("/api/export", params=params).json()["sessions"]
    assert len(docs) == len(items) == 2
    for exported, item in zip(docs, items, strict=True):
        metrics = exported["resultado"]["metrics"]
        pace = metrics.pop("pace_avg_s_km")
        assert pace["kind"] == "calculated"
        assert pace["value"] == pytest.approx(3600 / metrics["speed_avg_kmh"]["value"])
        assert exported == item["document"]
    assert docs[0]["local_date"] < docs[1]["local_date"]
    assert len(logged.get("/api/workouts", params={**params, "day": docs[0]["local_date"]}).json()) == 1
    assert logged.get("/api/workouts?modality=other").status_code == 422


def test_effective_metrics_match_across_stats_comparisons_and_exports(logged, upstream, monkeypatch):
    monkeypatch.setitem(DETAIL["summaryDTO"], "minHR", 98)
    monkeypatch.setitem(DETAIL["summaryDTO"], "averageSpeed", 2)
    assert logged.post("/api/garmin/activities/4312/import", json={}).status_code == 200
    identifier = "garmin-4312"
    path = "/api/workouts/" + identifier
    # Simula una importació anterior a la normalització de la FC mínima.
    with SessionLocal.begin() as db:
        row = db.scalar(select(Training).where(Training.id == identifier))
        result = row.document["resultado"]
        row.document = {**row.document, "resultado": {
            **result, "metrics": {k: v for k, v in result["metrics"].items() if k != "hr_min_bpm"},
        }}
        original_result = row.document["resultado"]
        archive = db.get(GarminImport, (row.space_id, identifier))
        original_blobs = (archive.archive, archive.fit)

    plan = {"targets": {
        "pace_avg_s_km": {"kind": "max", "value": 500},
        "hr_min_bpm": {"kind": "min", "value": 97},
        "hr_max_bpm": {"kind": "max", "value": 150},
    }}
    assert logged.put(path + "/plan", json={"revision": 1, "plan": plan}).status_code == 200
    workout = logged.get(path).json()
    compare = logged.get("/api/compare", params={"first": identifier, "second": identifier}).json()
    stats = logged.get("/api/statistics", params={"start": "2026-10-04", "end": "2026-10-04"}).json()
    point = next(point for point in stats["sport_evolution"] if point["id"] == identifier)
    exported = logged.get(path + "/export").json()["resultado"]["metrics"]
    garmin_export = logged.get(path + "/garmin/export").json()
    general = logged.get("/api/export?format=csv").text.lstrip("\ufeff")
    csv_row = next(row for row in csv.DictReader(io.StringIO(general), delimiter=";")
                   if row["Identificador"] == identifier)
    for key, label, unit, value in [("pace_avg_s_km", "Ritme mitjà", "s/km", 500),
                                    ("hr_min_bpm", "FC mínima", "bpm", 98)]:
        assert workout["comparisons"][key]["value"] == compare[key]["first"] == value
        assert workout["comparisons"][key]["status"] == "favorable"
        assert compare[key]["difference"] == 0
        assert point["metrics"][key] == exported[key]["value"] == value
        assert garmin_export["summary"]["metrics"][key]["value"] == value
        assert float(csv_row[f"{label} ({unit})"]) == value
    assert exported["pace_avg_s_km"]["kind"] == "calculated"
    assert csv_row["Font: Ritme mitjà"] == "Càlcul"
    assert point["provenance"]["pace_avg_s_km"]["calculation"] == "3600 / speed_avg_kmh"
    assert compare["hr_min_bpm"]["first_provenance"]["field"] == "summaryDTO.minHR"
    assert workout["comparisons"]["hr_max_bpm"]["value"] is None
    assert "hr_max_bpm" not in exported
    assert workout["document"]["resultado"] == garmin_export["workout"]["resultado"] == original_result
    with SessionLocal() as db:
        archive = db.scalar(select(GarminImport).where(GarminImport.training_id == identifier))
        assert (archive.archive, archive.fit) == original_blobs


def test_recorded_pace_and_zero_are_preserved():
    from app.metric_readings import resolve_metrics

    recorded_pace = {"value": 420, "source": "user", "kind": "observed"}
    for speed in [None, {"value": 0, "source": "user"}, {"value": 0.1, "source": "user"}]:
        metrics = {"speed_avg_kmh": speed, "resp_min_bpm": {"value": 0, "source": "fit"}}
        doc = {"resultado": {"metrics": metrics}}
        assert resolve_metrics(doc) == (metrics, {})
        metrics["pace_avg_s_km"] = recorded_pace
        assert resolve_metrics(doc) == (metrics, {})
