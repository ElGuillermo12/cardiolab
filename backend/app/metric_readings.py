"""Projecció de lectura de les mètriques d'una sessió."""

import gzip
import json

from .domain import METRICS
from .garmin_view import overview


def archive_data(archive):
    return json.loads(gzip.decompress(archive)) if archive is not None else None


def resolve_metrics(document, summary=None):
    """Retorna lectures i procedència sense escriure al document ni a l'arxiu."""
    readings = dict(document["resultado"]["metrics"])
    provenance = {}
    for key, archived in (summary or {}).items():
        value = archived["value"]
        minimum, maximum = METRICS[key][2:]
        if readings.get(key) is None and minimum <= value <= maximum:
            readings[key] = {
                "value": value,
                "source": "fit" if archived["source"] == "FIT" else "garmin",
                "kind": "estimated" if key in {"calories_kcal", "speed_avg_kmh", "speed_max_kmh"} else "observed",
            }
            provenance[key] = archived

    speed = readings.get("speed_avg_kmh")
    if readings.get("pace_avg_s_km") is None and speed and speed["value"] > 0:
        pace = 3600 / speed["value"]
        if pace <= METRICS["pace_avg_s_km"][3]:
            readings["pace_avg_s_km"] = {"value": pace, "source": "calculated", "kind": "calculated"}
            provenance["pace_avg_s_km"] = {
                "calculation": "3600 / speed_avg_kmh",
                "inputs": {"speed_avg_kmh": {**speed, **provenance.get("speed_avg_kmh", {})}},
            }
    return readings, provenance


def resolve_workout(document, data=None, summary=None):
    if summary is None and data is not None:
        summary = overview(data, include_charts=False)["summary"]
    readings, provenance = resolve_metrics(document, summary)
    return {**document, "resultado": {**document["resultado"], "metrics": readings}}, provenance
