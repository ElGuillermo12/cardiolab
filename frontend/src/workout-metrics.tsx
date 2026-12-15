import { Wind, Timer, Route, Flame, Heart, HeartPulse, Gauge, Zap } from "lucide-react";
import { fmt, metrics } from "./data";

const styles: Record<string, [typeof Timer, string]> = {
  duration_s: [Timer, "violet"], distance_m: [Route, "distance"],
  speed_avg_kmh: [Gauge, "blue"], speed_max_kmh: [Zap, "blue"],
  hr_min_bpm: [HeartPulse, "red"], resp_avg_bpm: [Wind, "teal"],
  hr_avg_bpm: [Heart, "red"], hr_max_bpm: [HeartPulse, "red"],
  calories_kcal: [Flame, "orange"],
};

export function durationParts(seconds: number) {
  const total = Math.floor(seconds);
  const hours = Math.floor(total / 3600);
  return [...(hours ? [[hours, "h"]] : []), [Math.floor(total / 60) % 60, "min"], [total % 60, "s"]];
}

export function MetricTile({ name, value, note, label }: { name: string; value?: number | null; note?: string; label?: string }) {
  const [Icon, tone] = styles[name];
  const parts = value == null ? [] : name === "duration_s" ? durationParts(value)
    : name === "distance_m" ? [[(value / 1000).toLocaleString("ca-ES", { minimumFractionDigits: 2, maximumFractionDigits: 3 }), "km"]]
    : [[fmt(value, 2), metrics[name][1]]];
  return <div className={`metric-tile tone-${tone}`}>
    <dt><span className="workout-icon"><Icon size={18} /></span>{label || metrics[name][0]}</dt>
    <dd>{parts.length ? parts.map(([n, unit]) =>
      <span key={unit}>{n} <small>{unit}</small>{" "}</span>) : <small>No registrat</small>}</dd>
    {note && <dd className="metric-note">{note}</dd>}
  </div>;
}
