"""Projeccions del fitxer desat. Les dades originals continuen a l'arxiu."""

import re
from collections import defaultdict
from datetime import datetime

from .domain import METRICS


CATEGORIES = ("session", "heart", "movement", "power", "laps", "sets", "samples", "technical")
JSON_UNITS = {
    **dict.fromkeys(("duration", "elapsedDuration", "movingDuration", "minActivityLapDuration"), "s"),
    **dict.fromkeys(("distance", "elevationGain", "elevationLoss", "maxElevation", "minElevation"), "m"),
    **dict.fromkeys(("averageSpeed", "averageMovingSpeed", "maxSpeed"), "m/s"),
    **dict.fromkeys(("averageHR", "minHR", "maxHR"), "bpm"),
    **dict.fromkeys(("averageRespirationRate", "avgRespirationRate", "maxRespirationRate", "minRespirationRate"), "respiracions/min"),
    **dict.fromkeys(("averagePower", "minPower", "maxPower", "avgPower", "normalizedPower", "normPower"), "W"),
    **dict.fromkeys(("calories", "bmrCalories", "totalWork"), "kcal"),
    **dict.fromkeys(("moderateIntensityMinutes", "vigorousIntensityMinutes"), "min"),
    **dict.fromkeys(("avgStrideLength", "strideLength", "avgVerticalOscillation", "verticalOscillation"), "cm"),
    **dict.fromkeys(("avgGroundContactTime", "groundContactTime"), "ms"),
    **dict.fromkeys(("minTemperature", "maxTemperature", "averageTemperature"), "°C"),
    **dict.fromkeys(("averageRunningCadenceInStepsPerMinute", "maxRunningCadenceInStepsPerMinute",
                    "averageRunCadence", "maxRunCadence", "maxDoubleCadence"), "passos/min"),
    **dict.fromkeys(("activityId", "activityUUID", "typeId", "parentTypeId"), "identificador"),
    **dict.fromkeys(("avgStepLength", "maxDistance", "maxDistanceWithPrecision"), "m"),
    "avgStepFrequency": "passos/min", "eBikeBatteryRemaining": "%", "noOfSplits": "trams",
    "lastUpdateDate": "data i hora UTC", "uploadedDate": "data i hora UTC",
    "steps": "passos", "lapCount": "voltes", "waterEstimated": "ml",
    "totalSets": "sèries", "activeSets": "sèries", "sets": "sèries",
    "totalReps": "repeticions", "totalExerciseReps": "repeticions", "reps": "repeticions",
    "maxWeight": "g", "volume": "g × repeticions",
    "beginTimestamp": "ms des de l’època Unix (UTC)",
    "startTimeLocal": "data i hora local", "startTimeGMT": "data i hora UTC", "endTimeGMT": "data i hora UTC",
}
SERIES = (
    ("heart", "Freqüència cardíaca", "bpm", ("heart_rate",), 1),
    ("heart", "Respiració", "respiracions/min", ("enhanced_respiration_rate", "respiration_rate"), 1),
    ("movement", "Velocitat estimada", "km/h", ("enhanced_speed", "speed"), 3.6),
    ("movement", "Distància a les mostres", "m", ("distance",), 1),
    ("movement", "Cadència", "passos/min", ("cadence", "fractional_cadence"), 2),
    ("movement", "Longitud del pas", "cm", ("step_length",), 0.1),
    ("movement", "Contacte amb el terra", "ms", ("stance_time",), 1),
    ("movement", "Oscil·lació vertical", "cm", ("vertical_oscillation",), 0.1),
    ("movement", "Ràtio vertical", "%", ("vertical_ratio",), 1),
    ("movement", "Altitud", "m", ("enhanced_altitude", "altitude"), 1),
    ("power", "Potència", "W", ("power",), 1),
    ("technical", "Temperatura", "°C", ("temperature",), 1),
)


def number(value):
    return type(value) in (float, int)


def categorize(path):
    name = path.lower().replace("_", "")
    if name.isdigit():
        return "technical"
    if any(key in name for key in ("workouts", "reps", "exercises", "activesets", "totalsets")):
        return "sets"
    if any(key in name for key in ("split", "lapcount", "lapduration")):
        return "laps"
    if name.endswith("distance"):
        return "session"
    if any(key in name for key in ("heart", "heartrate", "averagehr", "maxhr", "minhr", "respiration", "hrtimeinzone")):
        return "heart"
    if any(key in name for key in ("power", "effect", "trainingload", "bodybattery", "intensityminutes", "totalwork")):
        return "power"
    if any(key in name for key in ("speed", "cadence", "pace", "contact", "stride", "vertical", "altitude", "stancetime", "steps", "steplength", "oscillation")):
        return "movement"
    if any(key in name for key in ("metadata", "timezone")):
        return "technical"
    return "session"


def json_fields(rows, title):
    fields = {}
    for row in rows:
        for path, value in row.items():
            name = path.rsplit(".", 1)[-1]
            if title == "summarizedExerciseSets" and name == "duration":
                unit = "ms"
            elif re.fullmatch(r"(hr|power)TimeInZone_\d+", name):
                unit = "s"
            else:
                unit = JSON_UNITS.get(name)
            if isinstance(value, bool):
                unit = "booleà"
            fields.setdefault(path, {"id": path, "unit": unit, "type": "boolean" if isinstance(value, bool) else None})
    return fields


def flatten(value, prefix="", arrays=None):
    if isinstance(value, dict) and value:
        for key, child in value.items():
            path = f"{prefix}.{key}" if prefix else key
            yield from flatten(child, path, arrays)
    elif isinstance(value, list) and value and arrays is not None:
        arrays[prefix] = value
    else:
        yield prefix or "valor", value


def json_tables(sources):
    labels = {"listing": "Llistat", "detail": "Detall JSON", "workouts": "Entrenaments vinculats"}
    for source, value in sources.items():
        labels_for_category = defaultdict(dict)
        arrays = {}
        for path, child in flatten(value, "workouts" if source == "workouts" else "", arrays):
            labels_for_category[categorize(path)][path] = child
        for category, row in labels_for_category.items():
            rows = [row]
            yield {"id": f"{source}:{category}", "title": labels[source], "source": labels[source],
                   "category": category, "fields": json_fields(rows, ""), "rows": rows}
        for path, items in arrays.items():
            rows = [dict(flatten(item)) for item in items]
            yield {"id": f"{source}:{path}", "title": path, "source": labels[source],
                   "category": categorize(path), "fields": json_fields(rows, path), "rows": rows}


def tables(data):
    yield from json_tables(data["sources"])
    definitions = []
    for identifier, group in data["fit"]["messages"].items():
        name = group["name"]
        if name == "record":
            category = "samples"
        elif name == "time_in_zone":
            category = "heart"
        elif name in {"lap", "split", "split_summary"}:
            category = "laps"
        elif name in {"set", "workout", "workout_step", "exercise_title"}:
            category = "sets"
        elif name in {"activity", "session", "sport"}:
            category = "session"
        else:
            category = "technical"
        fields = dict(group["fields"])
        rows = [row["values"] for row in group["rows"]]
        for index, definition in group["definitions"].items():
            definitions.append({"message_id": group["id"], "message_name": name,
                                "definition": index, **definition})
        raw_fields = {key for row in group["rows"] for key in row["raw"]}
        for key in sorted((raw_fields | {key for row in rows for key in row}) - fields.keys()):
            fields[key] = {"id": key, "unit": None}
        yield {"id": f"fit:{identifier}", "title": f"{name} · {identifier}", "source": "FIT",
               "category": category, "fields": fields, "rows": rows,
               "originals": group["rows"]}
    if definitions:
        yield {"id": "fit:definitions", "title": "definitions", "source": "FIT", "category": "technical",
               "fields": json_fields(definitions, ""), "rows": definitions}


def fit_rows(data, name):
    return next(([row["values"] for row in group["rows"]]
                 for group in data["fit"]["messages"].values() if group["name"] == name), [])


def source_readings(listing, detail, session):
    keys = (
        ("aerobic_effect", "aerobicTrainingEffect", "total_training_effect", 1),
        ("anaerobic_effect", "anaerobicTrainingEffect", "total_anaerobic_training_effect", 1),
        ("vertical_ratio_pct", None, "avg_vertical_ratio", 1),
        ("power_avg_w", "averagePower", "avg_power", 1),
        ("power_max_w", "maxPower", "max_power", 1),
        ("cadence_spm", "averageRunningCadenceInStepsPerMinute", None, 1),
        ("vertical_oscillation_cm", "verticalOscillation", "avg_vertical_oscillation", 1),
        ("ground_contact_ms", "groundContactTime", "avg_stance_time", 1),
        ("stride_m", "strideLength", "avg_step_length", 0.01),
        ("duration_s", "duration", "total_timer_time", 1),
        ("distance_m", "distance", "total_distance", 1),
        ("calories_kcal", "calories", "total_calories", 1),
        ("hr_min_bpm", "minHR", "min_heart_rate", 1),
        ("resp_avg_bpm", "averageRespirationRate", "enhanced_avg_respiration_rate", 1),
        ("resp_min_bpm", "minRespirationRate", "enhanced_min_respiration_rate", 1),
        ("resp_max_bpm", "maxRespirationRate", "enhanced_max_respiration_rate", 1),
        ("hr_avg_bpm", "averageHR", "avg_heart_rate", 1),
        ("hr_max_bpm", "maxHR", "max_heart_rate", 1),
        ("speed_avg_kmh", "averageSpeed", "enhanced_avg_speed", 3.6),
        ("speed_max_kmh", "maxSpeed", "enhanced_max_speed", 3.6),
    )
    result = {}
    for metric, field, fit_field, factor in keys:
        for source, name, obj in (("Detall JSON", "summaryDTO." + (field or ""), detail),
                                  ("Llistat", field, listing), ("FIT", "session." + (fit_field or ""), session)):
            if not name or name.endswith("."):
                continue
            value = obj.get(name.rsplit(".", 1)[-1])
            if source != "FIT" and not number(value):
                alternative = {"resp_avg_bpm": "avgRespirationRate", "power_avg_w": "avgPower", "stride_m": "avgStrideLength",
                               "ground_contact_ms": "avgGroundContactTime",
                               "vertical_oscillation_cm": "avgVerticalOscillation",
                               "cadence_spm": "averageRunCadence"}.get(metric)
                if alternative:
                    name = ("summaryDTO." if source == "Detall JSON" else "") + alternative
                    value = obj.get(alternative)
            if source == "FIT" and name.startswith("session.enhanced_") and value is None:
                name = name.replace("enhanced_", "")
                value = session.get(name.split(".")[-1])
            if number(value):
                if source == "FIT" and metric in ("vertical_oscillation_cm", "stride_m"):
                    factor = 0.1 if metric == "vertical_oscillation_cm" else 0.001
                    unit = "mm"
                else:
                    unit = "cm" if metric == "stride_m" else "m/s" if factor != 1 else METRICS[metric][1]
                result[metric] = {"value": value * factor, "original": value,
                                  "unit": METRICS[metric][1],
                                  "original_unit": unit,
                                  "calculation": "original * factor" if factor != 1 else None,
                                  "factor": factor, "source": source, "field": name}
                break
    return result


def utc_timestamp(value):
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
        except ValueError:
            pass
    return None


def cadence_cycles(row, prefix=""):
    whole = row.get(prefix + "cadence")
    if not number(whole):
        return None
    fraction = row.get(prefix + "fractional_cadence")
    return whole + (fraction if number(fraction) else 0)


def charts_for(records, start_time, running=True):
    timed = [(timestamp, record) for record in records
             if (timestamp := utc_timestamp(record.get("timestamp"))) is not None]
    if not timed:
        return []
    initial = utc_timestamp(start_time)
    if initial is None:
        initial = timed[0][0]
    charts = []
    for category, title, unit, fields, factor in SERIES:
        if title == "Cadència" and not running:
            continue
        if not any(number(row.get(field)) for _, row in timed for field in fields):
            continue
        points = []
        last = None
        for timestamp, row in timed:
            second = timestamp - initial
            if last is not None and second - last > 2:
                points.append([last + 1, None])
            value = cadence_cycles(row) if title == "Cadència" else next((row[field] for field in fields if number(row.get(field))), None)
            points.append([second, None if value is None else value * factor])
            last = second
        charts.append({"category": category, "title": title, "unit": unit, "fields": fields,
                       "factor": factor, "points": points})
    return charts


def overview(data, include_charts=True):
    listing = data["sources"].get("listing", {})
    details = data["sources"].get("detail", {})
    detail = details.get("summaryDTO") or {}
    session = next(iter(fit_rows(data, "session")), {})
    records = fit_rows(data, "record")
    running = data["activity"]["category"] in ("treadmill", "outdoor")
    charts = charts_for(records, session.get("start_time"), running) if include_charts else []
    summary = source_readings(listing, detail, session)
    cycles = cadence_cycles(session, "avg_")
    if running and cycles is not None and "cadence_spm" not in summary:
        summary["cadence_spm"] = {
            "value": 2 * cycles, "unit": "passos/min", "source": "FIT",
            "field": "session.avg_cadence", "original": session["avg_cadence"],
            "fraction": session.get("avg_fractional_cadence"), "original_unit": "rpm",
            "factor": 2, "calculation": "2 * (original + (fraction ?? 0))",
        }
    zones = heart_zones(listing, fit_rows(data, "time_in_zone"), summary.get("duration_s", {}).get("value"))
    movement = {}
    for row in fit_rows(data, "split_summary"):
        kind, duration = row.get("split_type"), row.get("total_timer_time")
        if kind in {"rwd_walk", "rwd_run", "rwd_stand"} and number(duration):
            movement[kind] = {"duration": duration, "source": "FIT · split_summary"}
    for row in details.get("splitSummaries") or []:
        kind, duration = str(row.get("splitType", "")).lower(), row.get("duration")
        if kind in {"rwd_walk", "rwd_run", "rwd_stand"} and kind not in movement and number(duration):
            movement[kind] = {"duration": duration, "source": "Detall JSON · splitSummaries"}
    respiration = next(
        ({"value": obj[field], "source": source, "field": field}
         for obj, source, fields in ((detail, "Detall JSON", ("averageRespirationRate", "avgRespirationRate")),
                                     (listing, "Llistat", ("averageRespirationRate", "avgRespirationRate")),
                                     (session, "FIT", ("enhanced_avg_respiration_rate", "avg_respiration_rate")))
         for field in fields if number(obj.get(field))), None,
    )
    sample_distance = next((row["distance"] for row in reversed(records) if number(row.get("distance"))), None)
    manual_distance = data.get("manual_distance") is True
    calibration = "not_applicable"
    if data["activity"]["category"] == "treadmill":
        calibration = "confirmed" if manual_distance else "unknown"
    return {
        "activity": data["activity"], "manual_distance": manual_distance,
        "distance_calibration": calibration,
        "summary": summary,
        "sample_distance": sample_distance, "charts": charts, "zones": zones,
        "movement": movement, "respiration": respiration,
    }


def heart_zones(listing, records, total):
    zone_record = next((r for r in records if r.get("reference_mesg") == "session"), {})
    limits = zone_record.get("hr_zone_high_boundary") or []
    times = zone_record.get("time_in_hr_zone") or []
    zones = []
    remaining = total
    if not isinstance(times, list):
        times = []
    if not isinstance(limits, list):
        limits = []

    def add(index, label, duration, source):
        zone = {"index": index, "label": label, "duration": duration, "source": source, "unit": "s"}
        if total and total > 0:
            zone["percent"] = duration * 100 / total
        if index is not None:
            if index > 0 and index <= len(limits) and number(limits[index - 1]):
                zone["lower"] = limits[index - 1]
            if index < len(limits) and number(limits[index]):
                zone["upper"] = limits[index]
        zones.append(zone)

    for index in range(1, 6):
        seconds = listing.get(f"hrTimeInZone_{index}")
        source = "Llistat"
        if not number(seconds) and index < len(times):
            seconds = times[index]
            source = "FIT"
        if number(seconds):
            add(index, f"Zona {index}", seconds, source)
            if remaining is not None:
                remaining -= seconds
    for index, seconds in enumerate(times):
        if 1 <= index <= 5 or not number(seconds) or seconds <= 0:
            continue
        label = "Per sota de la zona 1" if index == 0 else "Per sobre de la zona 5"
        add(index, label, seconds, "FIT")
        if remaining is not None:
            remaining -= seconds
    if zones and remaining is not None and remaining > 0.001:
        add(None, "Temps sense classificar", round(remaining, 6), "CardioLab")
    return zones


def export_summary(data):
    view = overview(data, include_charts=False)
    activity = data["activity"]
    return {
        "activity_id": activity["id"], "type": activity["category"],
        "started_local": activity["started_local"], "manual_distance": view["manual_distance"],
        "distance_calibration": view["distance_calibration"],
        "metrics": view["summary"],
        "last_record_distance": {"value": view["sample_distance"], "unit": "m",
                                 "source": "FIT", "field": "record.distance", "selection": "last_non_null"},
        "heart_zones": view["zones"],
        "zone_calculations": {
            "percent": "duration * 100 / metrics.duration_s.value",
            "limits": "FIT time_in_zone.hr_zone_high_boundary (bpm)",
            "unclassified": "metrics.duration_s.value - sum(recorded_zone_durations)",
        },
        "movement": {key: {**reading, "unit": "s"} for key, reading in view["movement"].items()},
        "respiration": {**view["respiration"], "unit": "respiracions/min"} if view["respiration"] else None,
    }


def category_index(items):
    result = {key: [] for key in CATEGORIES}
    for item in items:
        by_category = defaultdict(list)
        for key in item["fields"]:
            category = field_category(item, key)
            by_category[category].append(key)
        source, identifier = item["id"].split(":", 1)
        if source == "fit":
            location = "fit.messages.*.definitions" if identifier == "definitions" else f"fit.messages.{identifier}.rows[].values"
        else:
            location = f"sources.{source}"
            if item["title"] != item["source"]:
                location += "[]" if source == "workouts" else f".{identifier}[]"
        for category, fields in by_category.items():
            result[category].append({"table": item["id"], "source": item["source"],
                                     "path": location, "fields": fields, "count": len(item["rows"])})
    return result


def field_category(item, key):
    if item["category"] == "session":
        return categorize(key)
    return item["category"]
