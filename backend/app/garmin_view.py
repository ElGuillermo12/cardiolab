"""Projeccions del fitxer desat. Les dades originals continuen a l'arxiu."""

from collections import defaultdict
from datetime import datetime
import re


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
    ("movement", "Cadència", "cicles/min", ("cadence",), 1),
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
    name = path.lower()
    if any(key in name for key in ("workouts", "reps", "exercises", "activesets", "totalsets")):
        return "sets"
    if any(key in name for key in ("split", "lap")):
        return "laps"
    if any(key in name for key in ("heart", "heartrate", "averagehr", "maxhr", "minhr", "respiration", "hrtimeinzone")):
        return "heart"
    if any(key in name for key in ("power", "effect", "trainingload", "bodybattery", "intensityminutes", "totalwork")):
        return "power"
    if any(key in name for key in ("speed", "cadence", "pace", "contact", "stride", "vertical", "altitude")):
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
        yield {"id": f"fit:{identifier}", "title": f"{name} · {identifier}", "source": "FIT",
               "category": category, "fields": fields, "rows": rows}


def fit_rows(data, name):
    return next(([row["values"] for row in group["rows"]]
                 for group in data["fit"]["messages"].values() if group["name"] == name), [])


def source_readings(listing, detail, session):
    keys = (
        ("duration_s", "duration", "total_timer_time", 1),
        ("distance_m", "distance", "total_distance", 1),
        ("calories_kcal", "calories", "total_calories", 1),
        ("hr_avg_bpm", "averageHR", "avg_heart_rate", 1),
        ("hr_max_bpm", "maxHR", "max_heart_rate", 1),
        ("speed_avg_kmh", "averageSpeed", "enhanced_avg_speed", 3.6),
        ("speed_max_kmh", "maxSpeed", "enhanced_max_speed", 3.6),
    )
    result = {}
    for metric, field, fit_field, factor in keys:
        for source, name, obj in (("Detall JSON", "summaryDTO." + field, detail),
                                  ("Llistat", field, listing), ("FIT", "session." + fit_field, session)):
            value = obj.get(name.rsplit(".", 1)[-1])
            if number(value):
                result[metric] = {"value": value * factor, "original": value,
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


def charts_for(records, start_time):
    timed = [(timestamp, record) for record in records
             if (timestamp := utc_timestamp(record.get("timestamp"))) is not None]
    if not timed:
        return []
    initial = utc_timestamp(start_time)
    if initial is None:
        initial = timed[0][0]
    charts = []
    for category, title, unit, fields, factor in SERIES:
        if not any(number(row.get(field)) for _, row in timed for field in fields):
            continue
        points = []
        last = None
        for timestamp, row in timed:
            second = timestamp - initial
            if last is not None and second - last > 2:
                points.append([last + 1, None])
            value = next((row[field] for field in fields if number(row.get(field))), None)
            points.append([second, None if value is None else value * factor])
            last = second
        charts.append({"category": category, "title": title, "unit": unit, "fields": fields,
                       "factor": factor, "points": points})
    return charts


def overview(data):
    listing = data["sources"]["listing"]
    details = data["sources"]["detail"]
    detail = details.get("summaryDTO") or {}
    session = next(iter(fit_rows(data, "session")), {})
    records = fit_rows(data, "record")
    charts = charts_for(records, session.get("start_time"))
    zones = [{"label": f"Zona {index}", "duration": listing[f"hrTimeInZone_{index}"], "source": "Llistat"}
             for index in range(1, 6) if number(listing.get(f"hrTimeInZone_{index}"))]
    if not zones:
        session_zones = next((r.get("time_in_hr_zone") for r in fit_rows(data, "time_in_zone")
                              if r.get("reference_mesg") == "session" and isinstance(r.get("time_in_hr_zone"), list)), [])
        zones = [{"label": f"Índex FIT {index}", "duration": value, "source": "FIT"}
                 for index, value in enumerate(session_zones) if number(value)]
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
    return {
        "activity": data["activity"], "manual_distance": data["manual_distance"],
        "summary": source_readings(listing, detail, session),
        "sample_distance": sample_distance, "charts": charts, "zones": zones,
        "movement": movement, "respiration": respiration,
    }
