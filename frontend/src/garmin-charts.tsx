import { useEffect, useMemo, useRef, useState, type PointerEvent } from "react";
import { Line } from "react-chartjs-2";
import type { Chart as ChartJS, ChartOptions } from "chart.js";
import { Activity, Route, Gauge, HeartPulse, Wind, Zap, Thermometer, RotateCcw } from "lucide-react";
import { fmt } from "./data";
import { activityDuration } from "./garmin";

export type Series = {
  category: string;
  title: string;
  unit: string;
  fields: string[];
  factor: number;
  points: [number, number | null][];
};
export type Zone = { label: string; index: number | null; duration: number; percent?: number; lower?: number; upper?: number };
export type Timeline = {
  start: number;
  end: number;
  selected: number | null;
  select: (time: number | null) => void;
  zoom: (range: [number, number] | null) => void;
  zoomed: boolean;
};

function chartStyle(chart: Series) {
  if (chart.category === "heart") return chart.fields.includes("heart_rate")
    ? { Icon: HeartPulse, tone: "red" } : { Icon: Wind, tone: "teal" };
  if (chart.category === "power") return { Icon: Zap, tone: "orange" };
  if (chart.fields.includes("temperature")) return { Icon: Thermometer, tone: "orange" };
  if (chart.fields.includes("distance")) return {Icon:Route,tone:"distance"};
  if (chart.fields.includes("speed")) return { Icon: Gauge, tone: "blue" };
  const tones: Record<string,string> = {distance:"distance",cadence:"teal",step_length:"stride",
    stance_time:"contact",vertical_oscillation:"vertical",vertical_ratio:"violet"};
  return { Icon: Activity, tone: tones[chart.fields[0]] || "teal" };
}

function timeTick(seconds: number) {
  const whole = Math.floor(seconds);
  const hh = Math.floor(whole / 3600);
  const mm = String(Math.floor(whole / 60) % 60).padStart(2, "0");
  const ss = String(whole % 60).padStart(2, "0");
  return `${hh ? hh + ":" : ""}${mm}:${ss}`;
}

export function SeriesChart({ chart, timeline, technical }: { chart: Series; timeline: Timeline; technical: boolean }) {
  const { Icon, tone } = chartStyle(chart);
  const container = useRef<HTMLDivElement>(null);
  const canvas = useRef<ChartJS<"line", { x: number; y: number | null }[]> | null>(null);
  const [palette, setPalette] = useState({ line: "#5653d8", grid: "#e3e8f0", text: "#62718a" });
  useEffect(() => {
    function refresh() {
      if (!container.current) return;
      const style = getComputedStyle(container.current);
      setPalette({ line: style.getPropertyValue("--tone").trim(), grid: style.getPropertyValue("--line").trim(),
        text: style.getPropertyValue("--muted").trim() });
    }
    const observer = new MutationObserver(refresh);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    refresh();
    return () => observer.disconnect();
  }, []);
  const { start, end, selected } = timeline;
  const [drag, setDrag] = useState<number | null>(null);
  const cumulative = chart.fields.includes("distance");
  const stats = useMemo(() => {
    let first = 0, last = 0, count = 0, sum = 0, min = Infinity, max = -Infinity;
    for (const [time, value] of chart.points) {
      if (value === null || time < start || time > end) continue;
      if (!count) first = value;
      last = value;
      count++;
      sum += value;
      min = Math.min(min, value);
      max = Math.max(max, value);
    }
    return count ? cumulative ? [first,last] : [min, sum / count, max] : [];
  }, [chart, start, end]);
  const points = useMemo(() => chart.points.map(([x, y]) => ({ x, y })), [chart]);
  const lookup = useMemo(() => new Map(chart.points), [chart]);
  const data = useMemo(() => ({ datasets: [{
    data: points, label: chart.title, borderColor: palette.line, backgroundColor: palette.line + "15",
    borderWidth: 1.7, fill: "start", spanGaps: false, pointHoverRadius: 0,
    pointRadius: points.map((point, i) => point.y != null && points[i-1]?.y == null && points[i+1]?.y == null ? 2 : 0),
  }] }), [points, chart.title, palette]);
  const options = useMemo<ChartOptions<"line">>(() => ({
    responsive: true, maintainAspectRatio: false, parsing: false, animation: false, events: [],
    scales: {
      x: { type: "linear", min: start, max: end, grid: { display: false },
        ticks: { color: palette.text, maxTicksLimit: 6, precision: 0, maxRotation: 0, callback: n => timeTick(Number(n)) } },
      y: { afterFit: axis => { axis.width = 48; }, grid: { color: palette.grid },
        ticks: { color: palette.text, maxTicksLimit: 6, callback: n => fmt(Number(n), 2) } },
    },
    plugins: { legend: { display: false }, tooltip: { enabled: false } },
  }), [start, end, palette]);

  function position(event: PointerEvent<HTMLDivElement>) {
    const scale = canvas.current?.scales.x;
    const pixel = event.clientX - event.currentTarget.getBoundingClientRect().left;
    return Math.max(start, Math.min(end, Math.round(scale?.getValueForPixel(pixel) ?? start)));
  }
  const x = canvas.current?.scales.x;
  const cursor = selected == null ? null : x?.getPixelForValue(selected);
  const left = drag == null ? null : x?.getPixelForValue(drag);
  const current = selected == null ? null : lookup.get(selected);
  return <section className={`panel garmin-series tone-${tone}`}>
    <header>
      <h3><span className="workout-icon"><Icon size={19}/></span>{cumulative ? "Distància acumulada segons el rellotge" : chart.title} <small>{chart.unit}</small></h3>
      {timeline.zoomed && <button className="secondary" onClick={() => timeline.zoom(null)}><RotateCcw size={15}/>Tota la sessió</button>}
    </header>
    <div className="series-info">
      <dl aria-label="Valors calculats a partir de les mostres de l’interval">
        {stats.map((value, i) => <div key={i}><dt>{(cumulative ? ["Distància inicial","Distància final"] : ["Mínim", "Mitjana", "Màxim"])[i]}</dt><dd>{fmt(value, 2)}</dd></div>)}
      </dl>
      <span className="muted small">{cumulative?"Primera i última mostra amb distància":"Càlcul sobre les mostres de l’interval"}</span>
    </div>
    <div className="garmin-chart" ref={container} tabIndex={0} role="group" aria-label={`Consulta ${chart.title}`}
      onKeyDown={event => {
        if (event.key === "Escape") timeline.zoom(null);
        if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
        event.preventDefault();
        const step = event.key === "ArrowRight" ? 1 : -1;
        timeline.select(Math.min(end, Math.max(start, selected == null ? start : selected + step)));
      }}
      onPointerDown={event => {
        event.currentTarget.setPointerCapture(event.pointerId);
        setDrag(position(event));
        timeline.select(position(event));
      }}
      onPointerMove={event => timeline.select(position(event))}
      onPointerLeave={event => { if (drag == null && event.pointerType === "mouse") timeline.select(null); }}
      onPointerCancel={() => setDrag(null)}
      onPointerUp={event => {
        const second = position(event);
        if (drag !== null && Math.abs(second - drag) >= Math.max(2, (end - start) * .025))
          timeline.zoom([Math.min(drag, second), Math.max(drag, second)]);
        setDrag(null);
      }}>
      <Line ref={canvas} aria-label={cumulative ? "Distància acumulada segons el rellotge" : chart.title} role="img" options={options} data={data}/>
      {cursor != null && selected != null && <>
        <div className="series-cursor" style={{left: cursor}}/>
        {left != null && <div className="series-selection" style={{left: Math.min(left, cursor), width: Math.abs(left - cursor)}}/>}
        <output className="series-tooltip" style={{left: `clamp(0px, ${cursor - 74}px, 100% - 148px)`}}>
          {activityDuration(selected)}<strong>{current == null ? "Sense mostra" : `${fmt(current, 3)} ${chart.unit}`}</strong>
        </output>
      </>}
    </div>
    {technical && <p className="muted small">FIT · <code>{chart.fields.join(" / ")}</code>
      {chart.fields.includes("cadence") ? " · Doble de la suma de la cadència i la fracció disponible" : chart.factor !== 1 && <> · Conversió × {fmt(chart.factor, 3)}</>}</p>}
  </section>;
}

export function HeartZones({ zones }: { zones: Zone[] }) {
  if (!zones.length) return <p className="muted">Temps per zones no registrat.</p>;
  return <section className="panel heart-zones">
    <h3><HeartPulse size={20}/> Temps per zones cardíaques</h3>
    {zones.map(({ label, duration, percent, index, lower, upper }) => {
      const range = lower != null && upper != null ? `${lower}–${upper} ppm`
        : lower != null ? `Des de ${lower} ppm` : upper != null ? `Fins a ${upper} ppm` : "";
      return <div key={label} className={`garmin-zone zone-${index}`}>
        <div><strong>{label}</strong><small>{range}</small></div>
        <div className="zone-track"><span style={{width: `${Math.min(100, percent ?? 0)}%`}} /></div>
        <span>{duration > 0 && duration < 1 ? `${fmt(duration, 3)} s` : activityDuration(duration)}</span>
        <strong>{percent == null ? "—" : percent > 0 && percent < .05 ? "< 0,1 %" : `${fmt(percent, 1)} %`}</strong>
      </div>;
    })}
    <p className="muted small">Percentatges calculats sobre la durada total de la sessió.</p>
  </section>;
}
