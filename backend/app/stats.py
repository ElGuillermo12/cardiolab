from collections import defaultdict
from datetime import date, timedelta
from .domain import activity_summary, metric_value


def volume(docs):
    out = {"sessions": len(docs)}
    for key in ["duration_s", "distance_m"]:
        values = [metric_value(d, key) for d in docs]
        known = [v for v in values if v is not None]
        out[key] = sum(known) if known or not docs else None
        out[key + "_coverage"] = len(known)
    return out


def statistics(docs, weights, start, end, today=None):
    today = today or date.today()
    selected = [d for d in docs if start <= date.fromisoformat(d["local_date"]) <= end]
    weeks, months = {}, {}
    cursor = start - timedelta(days=start.weekday())
    while cursor <= end:
        weeks[cursor.isoformat()] = []
        cursor += timedelta(days=7)
    cursor = start.replace(day=1)
    while cursor <= end:
        months[cursor.isoformat()[:7]] = []
        cursor = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1)
    evolution = []
    for d in selected:
        day = date.fromisoformat(d["local_date"])
        weeks[(day - timedelta(days=day.weekday())).isoformat()].append(d)
        months[day.isoformat()[:7]].append(d)
        evolution.append(
            {
                "id": d["id"],
                "date": d["local_date"],
                "duration_s": metric_value(d, "duration_s"),
                "distance_m": metric_value(d, "distance_m"),
                **activity_summary(d),
            }
        )
    boundary = today - timedelta(days=today.weekday())

    def period(a, b):
        return volume([d for d in docs if a <= date.fromisoformat(d["local_date"]) < b])

    recent, prior = (
        period(boundary - timedelta(weeks=4), boundary),
        period(boundary - timedelta(weeks=8), boundary - timedelta(weeks=4)),
    )
    differences = {}
    for key in ["sessions", "duration_s", "distance_m"]:
        a, b = recent[key], prior[key]
        differences[key] = {
            "absolute": a - b if a is not None and b is not None else None,
            "percent": (a - b) / b * 100
            if a is not None and b not in [None, 0]
            else None,
        }
    # Agrupació sobre una àncora fixa: sense comparació transitiva que ampliï toleràncies.
    blocks = []
    for d in selected:
        for s in d.get("resultado", {}).get("segments", []):
            if s["activity"] not in ["walk", "run"] or any(
                s.get(k) is None for k in ["speed_kmh", "incline_pct", "hr_avg_bpm"]
            ):
                continue
            blocks.append(
                {
                    **s,
                    "duration_s": s["end_s"] - s["start_s"],
                    "session_id": d["id"],
                    "date": d["local_date"],
                    "modality": d.get("modality", "treadmill"),
                }
            )
    groups = []
    for block in blocks:
        group = next(
            (
                g
                for g in groups
                if g["activity"] == block["activity"]
                and g["modality"] == block["modality"]
                and abs(g["speed_kmh"] - block["speed_kmh"]) <= 0.3
                and abs(g["incline_pct"] - block["incline_pct"]) <= 0.5
                and abs(g["duration_s"] - block["duration_s"])
                <= max(15, g["duration_s"] * 0.1)
            ),
            None,
        )
        if group is None:
            group = {
                k: block[k]
                for k in [
                    "activity",
                    "modality",
                    "speed_kmh",
                    "incline_pct",
                    "duration_s",
                ]
            }
            group["blocks"] = []
            groups.append(group)
        group["blocks"].append(block)
    comparable = []
    for g in groups:
        if len({block["session_id"] for block in g["blocks"]}) < 2:
            continue
        g["count"] = len(g["blocks"])
        g["hr_avg_bpm"] = sum(
            b["hr_avg_bpm"] * b["duration_s"] for b in g["blocks"]
        ) / sum(b["duration_s"] for b in g["blocks"])
        comparable.append(g)
    # L’API ja proporciona els pesatges ordenats per data i ordre de registre.
    first_day, last_day = start.isoformat(), end.isoformat()
    w = [w for w in weights if first_day <= w["date"] <= last_day]
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "volume": volume(selected),
        "weekly": [{"period": k, **volume(v)} for k, v in sorted(weeks.items())],
        "monthly": [{"period": k, **volume(v)} for k, v in sorted(months.items())],
        "evolution": evolution,
        "four_weeks": {
            "recent_start": (boundary - timedelta(weeks=4)).isoformat(),
            "recent_end": (boundary - timedelta(days=1)).isoformat(),
            "prior_start": (boundary - timedelta(weeks=8)).isoformat(),
            "prior_end": (boundary - timedelta(weeks=4, days=1)).isoformat(),
            "recent": recent,
            "prior": prior,
            "differences": differences,
        },
        "heart_groups": comparable,
        "heart_descriptive": [
            {
                "id": d["id"],
                "date": d["local_date"],
                "hr_avg_bpm": metric_value(d, "hr_avg_bpm"),
                "hr_max_bpm": metric_value(d, "hr_max_bpm"),
            }
            for d in selected
        ],
        "weights": w,
        "weight_change_kg": w[-1]["kg"] - w[0]["kg"] if len(w) > 1 else None,
    }


def sport_evolution(docs, archives):
    """Normalitza agregats sense barrejar la distància calibrada amb la de les mostres."""
    import gzip
    import json
    from .garmin_view import overview, fit_rows, number

    result = []
    for doc in docs:
        readings = doc["resultado"]["metrics"]
        values = {k: v["value"] for k, v in readings.items() if v}
        sources = {k: v["source"] for k, v in readings.items() if v}
        point = {"id": doc["id"], "date": doc["local_date"], "modality": doc["modality"],
                 "metrics": values, "sources": sources}
        if doc["id"] in archives:
            data = json.loads(gzip.decompress(archives[doc["id"]]))
            view = overview(data, include_charts=False)
            point["manual_distance"] = view["manual_distance"]
            for key, reading in view["summary"].items():
                values[key] = reading["value"]
                sources[key] = reading["source"]
            for zone in view["zones"]:
                if zone["index"] is not None:
                    values[f'zone_{zone["index"]}_s'] = zone["duration"]
            splits = fit_rows(data, "split_summary")
            for mode in ("walk", "run"):
                kind = "rwd_" + mode
                if kind in view["movement"]:
                    values[mode + "_s"] = view["movement"][kind]["duration"]
                distance = next((r.get("total_distance") for r in splits
                                 if r.get("split_type") == kind and number(r.get("total_distance"))), None)
                if distance is None:
                    distance = next((r.get("distance") for r in data["sources"].get("detail", {}).get("splitSummaries") or []
                                     if str(r.get("splitType")).lower() == kind), None)
                if number(distance):
                    values[mode + "_m"] = distance
        if "pace_avg_s_km" not in values and values.get("speed_avg_kmh", 0) > 0:
            values["pace_avg_s_km"] = 3600 / values["speed_avg_kmh"]
            sources["pace_avg_s_km"] = "calculated"
        result.append(point)
    return result
