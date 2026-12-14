"""Contracte públic v1. Cap absència implica zero o cap activitat."""

from datetime import date, datetime, timezone as UTCZone
from typing import Literal
from zoneinfo import ZoneInfo
from pydantic import BaseModel, ConfigDict, Field, model_validator, field_validator

# Clau: etiqueta, unitat, mínim, màxim. Els identificadors són estables.
METRICS = {
    "duration_s": ("Durada", "s", 0, 86400),
    "distance_m": ("Distància", "m", 0, 500000),
    "calories_kcal": ("Calories estimades", "kcal", 0, 20000),
    "hr_min_bpm": ("FC mínima", "bpm", 20, 260),
    "resp_avg_bpm": ("Respiració mitjana", "respiracions/min", 0, 200),
    "resp_min_bpm": ("Respiració mínima", "respiracions/min", 0, 200),
    "resp_max_bpm": ("Respiració màxima", "respiracions/min", 0, 200),
    "hr_avg_bpm": ("FC mitjana", "bpm", 20, 260),
    "hr_max_bpm": ("FC màxima", "bpm", 20, 260),
    "speed_avg_kmh": ("Velocitat mitjana", "km/h", 0, 60),
    "speed_max_kmh": ("Velocitat màxima", "km/h", 0, 60),
    "pace_avg_s_km": ("Ritme mitjà", "s/km", 0, 7200),
    "pace_best_s_km": ("Millor ritme", "s/km", 0, 7200),
    "incline_max_pct": ("Pendent màxim de cinta", "%", -30, 50),
    "elevation_gain_m": ("Desnivell positiu", "m", 0, 20000),
    "power_avg_w": ("Potència mitjana", "W", 0, 5000),
    "power_max_w": ("Potència màxima", "W", 0, 5000),
    "cadence_spm": ("Cadència", "passos/min", 0, 300),
    "stride_m": ("Longitud de passa", "m", 0, 5),
    "vertical_oscillation_cm": ("Oscil·lació vertical", "cm", 0, 30),
    "ground_contact_ms": ("Contacte amb el terra", "ms", 0, 2000),
    "vertical_ratio_pct": ("Ràtio vertical", "%", 0, 50),
    "aerobic_effect": ("Efecte aeròbic", "", 0, 5),
    "anaerobic_effect": ("Efecte anaeròbic", "", 0, 5),
    "recovery_s": ("Temps de recuperació estimat", "s", 0, 604800),
}
Source = Literal["garmin", "fit", "treadmill", "user", "calculated", "unknown"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Reading(Model):
    value: float
    source: Source = "unknown"
    kind: Literal["observed", "estimated", "calculated"] = "observed"
    file: str | None = Field(None, max_length=255)


class Metric(Reading):
    alternatives: list[Reading] = Field(default_factory=list, max_length=20)


class Target(Model):
    kind: Literal["exact", "range", "min", "max"]
    value: float | None = None
    min: float | None = None
    max: float | None = None
    rule: Literal["match", "at_least", "at_most", "neutral"] = "match"

    @model_validator(mode="after")
    def coherent(self):
        if self.kind == "range":
            if (
                self.min is None
                or self.max is None
                or self.min > self.max
                or self.value is not None
            ):
                raise ValueError("El rang de l’objectiu no és vàlid.")
        elif self.value is None or self.min is not None or self.max is not None:
            raise ValueError("Cal indicar el valor de l’objectiu.")
        return self


def validate_metrics(metrics):
    for key, metric in metrics.items():
        if key not in METRICS:
            raise ValueError("Hi ha una mètrica desconeguda.")
        if metric is None:
            continue
        readings = [
            Reading(**metric.model_dump(exclude={"alternatives"})),
            *metric.alternatives,
        ]
        lo, hi = METRICS[key][2:]
        if any(not lo <= m.value <= hi for m in readings):
            raise ValueError(f"{METRICS[key][0]}: valor fora de rang.")
        priority = (
            ["treadmill", "garmin", "fit", "user", "calculated", "unknown"]
            if key == "incline_max_pct"
            else ["garmin", "fit", "treadmill", "user", "calculated", "unknown"]
        )
        readings.sort(key=lambda m: priority.index(m.source))
        chosen = readings.pop(0)
        metrics[key] = Metric(**chosen.model_dump(), alternatives=readings)
    return metrics


def validate_targets(targets):
    for key, target in targets.items():
        if key not in METRICS:
            raise ValueError("Hi ha un objectiu amb una mètrica desconeguda.")
        if target:
            for value in (target.value, target.min, target.max):
                if (
                    value is not None
                    and not METRICS[key][2] <= value <= METRICS[key][3]
                ):
                    raise ValueError("Hi ha un objectiu fora de rang.")
    return targets


class PlannedSegment(Model):
    id: str = Field(min_length=1, max_length=100)
    activity: Literal["walk", "run", "rest", "unknown"] = "unknown"
    description: str | None = Field(None, max_length=4000)
    targets: dict[str, Target | None] = Field(default_factory=dict)
    _targets = field_validator("targets")(validate_targets)


class Segment(Model):
    id: str = Field(min_length=1, max_length=100)
    planned_id: str | None = Field(None, max_length=100)
    start_s: float = Field(ge=0, le=86400)
    end_s: float = Field(gt=0, le=86400)
    activity: Literal["walk", "run", "rest", "unknown"] = "unknown"
    source: Source = "unknown"
    evidence: str | None = Field(None, max_length=4000)
    speed_kmh: float | None = Field(None, ge=0, le=60)
    incline_pct: float | None = Field(None, ge=-30, le=50)
    hr_avg_bpm: float | None = Field(None, ge=20, le=260)

    @model_validator(mode="after")
    def coherent(self):
        if self.end_s <= self.start_s:
            raise ValueError("El final del tram ha de ser posterior a l’inici.")
        if (
            self.activity != "unknown"
            and self.source == "unknown"
            and not self.evidence
        ):
            raise ValueError("Cal indicar la font o evidència del tipus de tram.")
        return self


class Sample(Model):
    time_s: float = Field(ge=0, le=86400)
    value: float | None = None
    source: Source = "unknown"
    gap_before: bool = False


class Recovery(Model):
    protocol: str = Field(min_length=1, max_length=500)
    after_s: float = Field(gt=0, le=3600)
    drop_bpm: float | None = Field(None, ge=-100, le=200)
    hr_bpm: float | None = Field(None, ge=20, le=260)
    source: Source = "unknown"


class Assessment(Model):
    text: str | None = Field(None, max_length=8000)
    status: Literal["favorable", "mixed", "unfavorable", "neutral"] = "neutral"


class Plan(Model):
    objective: str | None = Field(None, max_length=4000)
    description: str | None = Field(None, max_length=8000)
    instructions: str | None = Field(None, max_length=8000)
    targets: dict[str, Target | None] = Field(default_factory=dict)
    segments: list[PlannedSegment] = Field(default_factory=list, max_length=500)
    _targets = field_validator("targets")(validate_targets)


class Result(Model):
    metrics: dict[str, Metric | None] = Field(default_factory=dict)
    segments: list[Segment] = Field(default_factory=list, max_length=500)
    samples: dict[str, list[Sample]] = Field(default_factory=dict)
    recovery: list[Recovery] = Field(default_factory=list, max_length=20)
    changes: str | None = Field(None, max_length=8000)
    observations: str | None = Field(None, max_length=16000)
    assessment: Assessment | None = None
    _metrics = field_validator("metrics")(validate_metrics)

    @model_validator(mode="after")
    def coherent(self):
        duration = self.metrics.get("duration_s")
        for avg, maximum in [
            ("hr_min_bpm", "hr_avg_bpm"),
            ("hr_min_bpm", "hr_max_bpm"),
            ("hr_avg_bpm", "hr_max_bpm"),
            ("resp_min_bpm", "resp_avg_bpm"),
            ("resp_min_bpm", "resp_max_bpm"),
            ("resp_avg_bpm", "resp_max_bpm"),
            ("speed_avg_kmh", "speed_max_kmh"),
        ]:
            if (
                self.metrics.get(avg)
                and self.metrics.get(maximum)
                and self.metrics[avg].value > self.metrics[maximum].value
            ):
                raise ValueError("Revisa l’ordre del mínim, la mitjana i el màxim.")
        previous = 0
        for segment in self.segments:
            if segment.start_s < previous or (
                duration and segment.end_s > duration.value
            ):
                raise ValueError(
                    "Els trams se superposen, estan desordenats o superen la durada."
                )
            previous = segment.end_s
        for metric, samples in self.samples.items():
            if metric not in METRICS or len(samples) > 20000:
                raise ValueError("La sèrie temporal no és vàlida.")
            previous = -1
            for sample in samples:
                if sample.time_s <= previous or (
                    duration and sample.time_s > duration.value
                ):
                    raise ValueError(
                        "Les mostres han d’estar ordenades i dins de la sessió."
                    )
                if (
                    sample.value is not None
                    and not METRICS[metric][2] <= sample.value <= METRICS[metric][3]
                ):
                    raise ValueError("Una mostra està fora de rang.")
                previous = sample.time_s
        return self


class Workout(Model):
    schema_version: Literal[1] = 1
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    local_date: date
    local_time: str | None = Field(
        None, pattern=r"^([01]\d|2[0-3]):[0-5]\d(:[0-5]\d)?$"
    )
    occurred_at: datetime | None = None
    timezone: str | None = Field(None, max_length=80)
    date_source: str | None = Field(None, max_length=500)
    garmin_id: str | None = Field(None, min_length=1, max_length=100)
    modality: Literal["treadmill", "outdoor", "strength"] = "treadmill"
    status: Literal["completed", "partial", "interrupted"] = "completed"
    plan: Plan | None = None
    resultado: Result = Field(default_factory=Result)

    @model_validator(mode="after")
    def coherent(self):
        if self.local_date > date.today():
            raise ValueError("La data d’una sessió històrica no pot ser futura.")
        if self.timezone:
            try:
                ZoneInfo(self.timezone)
            except Exception:
                raise ValueError("La zona horària no és vàlida.")
        if self.occurred_at:
            if self.occurred_at.tzinfo is None or not self.timezone:
                raise ValueError(
                    "Un instant necessita desplaçament UTC i zona horària."
                )
            local = self.occurred_at.astimezone(ZoneInfo(self.timezone))
            if local.date() != self.local_date or (
                self.local_time
                and local.strftime("%H:%M:%S")[: len(self.local_time)]
                != self.local_time
            ):
                raise ValueError("L’instant i la data o hora locals no coincideixen.")
            self.occurred_at = self.occurred_at.astimezone(UTCZone.utc)
        planned = [s.id for s in self.plan.segments] if self.plan else []
        actual = [s.id for s in self.resultado.segments]
        if len(planned) != len(set(planned)) or len(actual) != len(set(actual)):
            raise ValueError("Els identificadors dels trams han de ser únics.")
        if any(
            s.planned_id and s.planned_id not in planned
            for s in self.resultado.segments
        ):
            raise ValueError(
                "Un tram realitzat fa referència a un tram previst inexistent."
            )
        return self


def merge_patch(old, patch):
    """Objectes: fusió recursiva; arrays: substitució; null: esborrat explícit."""
    if not isinstance(patch, dict):
        return patch
    result = dict(old) if isinstance(old, dict) else {}
    for key, value in patch.items():
        result[key] = merge_patch(result.get(key), value)
    return result


def metric_value(doc, key):
    m = doc.get("resultado", {}).get("metrics", {}).get(key)
    return m["value"] if m else None


def compare(value, target):
    if value is None or not target:
        return {"difference": None, "status": "neutral", "label": "No registrat"}
    kind = target["kind"]
    if kind == "range":
        diff = (
            value - target["min"]
            if value < target["min"]
            else value - target["max"]
            if value > target["max"]
            else 0
        )
        good = diff == 0
    else:
        diff = value - target["value"]
        rule = (
            "at_least"
            if kind == "min"
            else "at_most"
            if kind == "max"
            else target["rule"]
        )
        good = (
            diff >= 0
            if rule == "at_least"
            else diff <= 0
            if rule == "at_most"
            else abs(diff) < 1e-9
        )
    neutral = target["rule"] == "neutral"
    return {
        "difference": round(diff, 4),
        "status": "neutral" if neutral else "favorable" if good else "unfavorable",
        "label": "Sense valoració"
        if neutral
        else "Dins de l’objectiu"
        if good
        else "Fora de l’objectiu",
    }


def activity_summary(doc):
    segments = doc.get("resultado", {}).get("segments", [])
    duration = metric_value(doc, "duration_s")
    covered = sum(
        s["end_s"] - s["start_s"] for s in segments if s["activity"] != "unknown"
    )
    complete = (
        duration is not None
        and covered == duration
        and all(s["activity"] != "unknown" for s in segments)
    )

    def total(kind):
        found = [s for s in segments if s["activity"] == kind]
        return (
            sum(s["end_s"] - s["start_s"] for s in found) if found or complete else None
        )

    longest = current = 0
    end = None
    for s in segments:
        if s["activity"] == "run":
            current = (
                current + s["end_s"] - s["start_s"]
                if end == s["start_s"]
                else s["end_s"] - s["start_s"]
            )
            longest = max(longest, current)
            end = s["end_s"]
        else:
            current, end = 0, None
    return {
        "walk_s": total("walk"),
        "run_s": total("run"),
        "longest_run_s": longest if total("run") is not None else None,
        "complete": complete,
        "covered_s": covered,
        "duration_s": duration,
    }
