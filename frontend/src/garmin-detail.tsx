import { useMemo, useState } from "react";
import { Line } from "react-chartjs-2";
import type { ChartOptions, Plugin } from "chart.js";
import { Download, ChevronLeft } from "lucide-react";
import { activityDuration, activityName, type GarminActivity } from "./garmin";
import { dateFmt, fmt, metrics } from "./data";
import { ErrorBox, Heading, Loading, useLoad } from "./ui";
import { useSport, withAthlete } from "./sport";

type Chart = {
  category: string;
  title: string;
  unit: string;
  fields: string[];
  factor: number;
  points: [number, number | null][];
};
type Field = { id: string | number | null; unit: string | string[] | null; type?: string | null };
type Table = {
  id: string;
  title: string;
  source: string;
  category: string;
  fields: Record<string, Field>;
  rows: Record<string, unknown>[];
  count: number;
  page: number;
};
type Reading = { value: number; source: string; field: string; factor: number; original: number };
type Details = {
  activity: GarminActivity;
  manual_distance: boolean;
  sample_distance: number | null;
  summary: Record<string, Reading | undefined>;
  charts: Chart[];
  zones: { label: string; duration: number; source: string }[];
  movement: Record<string, { duration: number; source: string } | undefined>;
  respiration: { value: number; source: string; field: string } | null;
  tables: Table[];
};

const categories = {
  session: "Sessió",
  heart: "Freqüència cardíaca i respiració",
  movement: "Moviment i dinàmica",
  power: "Potència i esforç",
  laps: "Voltes i trams",
  sets: "Exercicis i sèries",
  samples: "Mostres",
  technical: "Camps tècnics",
};
const movementLabels = { rwd_walk: "Caminar", rwd_run: "Córrer", rwd_stand: "Aturat" };
const tabs = ["Resum", "Cor i respiració", "Ritme i moviment", "Potència i dinàmica de cursa", "Totes les dades de Garmin"] as const;
const exportPath = (path: string, format: string, athleteId?: number, table?: string) =>
  withAthlete(`/api${path}/export?format=${format}${table ? "&table=" + encodeURIComponent(table) : ""}`, athleteId);

function formatCell(row: Record<string, unknown>, key: string) {
  if (!Object.hasOwn(row, key)) return <span className="muted">Absent</span>;
  if (row[key] === null || row[key] === "") return <span className="muted">Buit</span>;
  if (typeof row[key] === "string") return String(row[key]);
  return JSON.stringify(row[key]);
}

function FieldTable({ table, path }: { table: Table; path: string }) {
  const [page, setPage] = useState(1);
  const { athleteId } = useSport();
  const { data: selected, error } = useLoad<Table>(
    page === 1 ? null : `${path}/table?table=${encodeURIComponent(table.id)}&page=${page}`,
  );
  const data = page === 1 ? table : selected?.page === page ? selected : null;
  const fields = Object.entries(table.fields);
  const pages = Math.ceil(table.count / 20);
  const fieldLabel = (key: string, field: Field) => <>
    <code>{key}</code>
    {table.source === "FIT" && field.id != null && String(field.id) !== key && <small> · camp {field.id}</small>}
    <small className="garmin-unit">{Array.isArray(field.unit) ? field.unit.join(" / ") : field.unit ?? "Unitat no confirmada"}</small>
  </>;
  return <section className="panel detail-panel garmin-field-card">
    <div className="garmin-header">
      <div>
        <h3>{table.title}</h3>
        <p className="small muted">{table.source} · {table.count} {table.count === 1 ? "fila" : "files"} · {fields.length} camps</p>
      </div>
      <a className="button secondary" href={exportPath(path, "csv", athleteId, table.id)} download>CSV</a>
    </div>
    {error && page > 1 ? <ErrorBox text={error} /> : !data ? <Loading /> :
      <div className="garmin-table-scroll" tabIndex={0} role="region" aria-label={`Taula ${table.title}`}>
        {table.count === 1 ? <table>
          <thead><tr><th>Camp i unitat</th><th>Valor</th></tr></thead>
          <tbody>{fields.map(([key, field]) => <tr key={key}>
            <th scope="row">{fieldLabel(key, field)}</th><td>{formatCell(data.rows[0], key)}</td>
          </tr>)}</tbody>
        </table> : <table>
          <thead><tr><th>Fila</th>{fields.map(([key, field]) => <th key={key}>{fieldLabel(key, field)}</th>)}</tr></thead>
          <tbody>{data.rows.map((row, index) => <tr key={index}>
            <th scope="row">{(page - 1) * 20 + index + 1}</th>
            {fields.map(([key]) => <td key={key}>{formatCell(row, key)}</td>)}
          </tr>)}</tbody>
        </table>}
      </div>}
    {pages > 1 && <div className="actions garmin-pagination">
      <button type="button" disabled={page === 1} onClick={() => setPage(page - 1)}>Anterior</button>
      <span>Pàgina {page} de {pages}</span>
      <button type="button" disabled={page === pages} onClick={() => setPage(page + 1)}>Següent</button>
    </div>}
  </section>;
}

type TimelineState = { from: number; until: number; selected: number | null; choose: (second: number) => void };
function SeriesChart({ chart, timeline }: { chart: Chart; timeline: TimelineState }) {
  const points = useMemo(() => chart.points.map(([x, y]) => ({ x, y })), [chart]);
  const nearest = timeline.selected === null ? undefined
    : chart.points.find(([second]) => second === timeline.selected);
  const color = "#0eab9b";
  const cursor: Plugin<"line"> = {
    id: "garmin-cursor",
    afterDatasetsDraw({ scales, ctx, chartArea }) {
      if (timeline.selected === null) return;
      const x = scales.x.getPixelForValue(timeline.selected);
      if (x < chartArea.left || x > chartArea.right) return;
      ctx.save();
      ctx.strokeStyle = color;
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      ctx.moveTo(x, chartArea.top);
      ctx.lineTo(x, chartArea.bottom);
      ctx.stroke();
      ctx.restore();
    },
  };
  const timeLabel = (value: number) => activityDuration(value);
  const options: ChartOptions<"line"> = {
    responsive: true, maintainAspectRatio: false, parsing: false, animation: false,
    interaction: { intersect: false, mode: "nearest", axis: "x" },
    onClick(event, _, instance) {
      if (event.x != null) {
        const second = instance.scales.x.getValueForPixel(event.x);
        if (second != null) {
          const chosen = points.reduce((best, point) =>
            Math.abs(point.x - second) < Math.abs(best.x - second) ? point : best);
          timeline.choose(chosen.x);
        }
      }
    },
    scales: {
      x: { type: "linear", min: timeline.from, max: timeline.until,
        ticks: { maxTicksLimit: 5, callback: (value) => timeLabel(Number(value)) } },
      y: { title: { display: true, text: chart.unit } },
    },
    plugins: {
      legend: { display: false },
      tooltip: { callbacks: {
        title: ([item]) => timeLabel(item.parsed.x ?? 0),
        label: (item) => `${fmt(item.parsed.y, 3)} ${chart.unit}`,
      } },
    },
  };
  return <section className="panel detail-panel garmin-series">
    <h3>{chart.title}</h3>
    <div className="garmin-chart">
      <Line aria-label={chart.title} role="img" options={options} plugins={[cursor]} redraw
        data={{ datasets: [{ label: chart.title, data: points, borderColor: color,
          backgroundColor: color, borderWidth: 1.5, pointRadius: points.length === 1 ? 3 : 0,
          pointHoverRadius: 4, spanGaps: false }] }} />
    </div>
    <p className="muted small">FIT · <code>{chart.fields.join(" / ")}</code>
      {chart.factor !== 1 && <> · Conversió × {fmt(chart.factor, 3)}</>}</p>
    {timeline.selected !== null && <p className="garmin-chart-reading" aria-live="polite">
      {activityDuration(timeline.selected)} · {nearest?.[1] == null ? "Sense mostra" : `${fmt(nearest[1], 3)} ${chart.unit}`}
    </p>}
  </section>;
}

function HeartZones({ zones }: { zones: Details["zones"] }) {
  if (!zones.length) return <p className="muted">Temps per zones no registrat.</p>;
  const max = Math.max(1, ...zones.map((zone) => zone.duration));
  return <section className="panel detail-panel">
    <h3>Temps per zones de freqüència cardíaca</h3>
    {zones.map((zone) => <div key={zone.label} className="garmin-zone">
      <span>{zone.label}</span>
      <meter min={0} max={max} value={zone.duration} aria-label={zone.label} />
      <span>{activityDuration(zone.duration)}</span>
    </div>)}
    <p className="small muted">Font · {zones[0].source}</p>
  </section>;
}

export function GarminDetail({ identifier }: { identifier: string }) {
  const path = `/workouts/${encodeURIComponent(identifier)}/garmin`;
  const { athleteId, readOnly } = useSport();
  const { data, error } = useLoad<Details>(path);
  const [tab, setTab] = useState<(typeof tabs)[number]>("Resum");
  const [from, setFrom] = useState(0);
  const [until, setUntil] = useState<number>();
  const [selected, setSelected] = useState<number | null>(null);
  if (error) return <ErrorBox text={error} />;
  if (!data) return <Loading />;
  const treadmill = data.activity.category === "treadmill";
  const available = treadmill ? tabs : [tabs[0], tabs[1], tabs[4]];
  const max = Math.max(1, Math.ceil(data.summary.duration_s?.value ?? 0),
    ...data.charts.map((chart) => chart.points.at(-1)?.[0] ?? 0));
  const end = until ?? max;
  const timeline = { from, until: end, selected, choose: setSelected };
  const renderCharts = (charts: Chart[]) => charts.map((chart) =>
    <SeriesChart key={chart.title} chart={chart} timeline={timeline} />);
  const timelineTools = <div className="panel garmin-timeline">
    <h3>Interval compartit dels gràfics</h3>
    <label>Inici (s)<input type="number" min={0} max={end - 1} value={from}
      onChange={(event) => setFrom(Math.max(0, Math.min(end - 1, event.target.valueAsNumber || 0)))} /></label>
    <label>Final (s)<input type="number" min={from + 1} max={max} value={end}
      onChange={(event) => setUntil(Math.max(from + 1, Math.min(max, event.target.valueAsNumber || max)))} /></label>
    <label>Punt (s)<input type="number" min={0} max={max} value={selected ?? ""}
      onChange={(event) => setSelected(event.target.value === "" ? null
        : Math.max(0, Math.min(max, event.target.valueAsNumber || 0)))} /></label>
    <button type="button" className="secondary" onClick={() => { setFrom(0); setUntil(undefined); setSelected(null); }}>
      Mostra tota la sessió
    </button>
  </div>;
  const all = tab === tabs[4];
  return <div className="garmin-workout">
    <a href="#/workouts" className="back-link"><ChevronLeft size={16} />Entrenaments</a>
    <Heading eyebrow={treadmill ? "Cinta · Garmin Connect" : "Força · Garmin Connect"}
      title={activityName(data.activity)}
      description={data.activity.started_local
        ? `${dateFmt(data.activity.started_local.slice(0, 10))} · ${data.activity.started_local.slice(11, 16)}` : undefined} />
    <nav className="garmin-detail-tabs" aria-label="Detall de Garmin">
      {available.map((name) => <button type="button" key={name}
        aria-current={tab === name ? "page" : undefined} className={tab === name ? "active" : ""}
        onClick={() => setTab(name)}>{name}</button>)}
    </nav>
    {tab === tabs[0] && <section className="panel detail-panel">
      <h2>Resum</h2>
      <dl className="garmin-metrics">
        {(treadmill
          ? ["duration_s", "distance_m", "speed_avg_kmh", "speed_max_kmh", "hr_avg_bpm", "hr_max_bpm"]
          : ["duration_s", "hr_avg_bpm", "hr_max_bpm", "calories_kcal"]).map((key) => {
          const reading = data.summary[key];
          const unit = key === "distance_m" ? "km" : metrics[key][1];
          const value = reading ? (key === "duration_s" ? activityDuration(reading.value)
            : `${fmt(key === "distance_m" ? reading.value / 1000 : reading.value, 2)} ${unit}`) : "No registrat";
          return <div key={key}>
            <dt>{metrics[key][0]}</dt><dd>{value}</dd>
            {reading && <p className="small muted">{key === "distance_m" && data.manual_distance
              ? "Distància de la cinta introduïda manualment al rellotge" : `Font · ${reading.source} · ${reading.field}`}</p>}
          </div>;
        })}
      </dl>
    </section>}
    {tab === tabs[1] && <>
      {data.charts.some((chart) => chart.category === "heart") && timelineTools}
      {renderCharts(data.charts.filter((chart) => chart.category === "heart"))}
      <HeartZones zones={data.zones} />
      {!data.charts.some((chart) => chart.title === "Respiració") && <section className="panel detail-panel">
        <h3>Respiració</h3>
        <p>{data.respiration ? `${fmt(data.respiration.value)} respiracions/min · ${data.respiration.source}` : "No registrada"}</p>
      </section>}
    </>}
    {tab === tabs[2] && <>
      {timelineTools}
      {renderCharts(data.charts.filter((chart) => ["Velocitat estimada", "Distància a les mostres"].includes(chart.title)))}
      <section className="panel detail-panel">
        <h3>Caminar, córrer i aturat segons Garmin</h3>
        <dl className="garmin-metrics">
          {Object.entries(movementLabels).map(([kind, label]) => <div key={kind}>
            <dt>{label}</dt><dd>{activityDuration(data.movement[kind]?.duration ?? null)}</dd>
            {data.movement[kind] && <p className="small muted">{data.movement[kind]?.source}</p>}
          </div>)}
        </dl>
        <p className="small muted">«Aturat» és la classificació de Garmin. Pot incloure moments en què caminaves.</p>
      </section>
    </>}
    {tab === tabs[3] && <>
      {timelineTools}
      {renderCharts(data.charts.filter((chart) =>
        chart.category === "power" || ["Cadència", "Longitud del pas", "Contacte amb el terra",
          "Oscil·lació vertical", "Ràtio vertical"].includes(chart.title)))}
    </>}
    {all && <>
      <div className="actions garmin-export">
        <a className="button primary" href={exportPath(path, "json", athleteId)} download><Download size={16} />
          {readOnly ? "Exporta" : "Exporta totes les dades"} (JSON)</a>
        <a className="button secondary" href={exportPath(path, "fit", athleteId)} download>FIT original</a>
      </div>
      {data.charts.length > 0 && timelineTools}
      {Object.entries(categories).map(([category, label]) => {
        const tables = data.tables.filter((table) => table.category === category);
        const series = data.charts.filter((chart) => chart.category === category);
        return (tables.length > 0 || series.length > 0) && <section key={category} className="garmin-data-category">
          <h2>{label}</h2>
          {category === "movement" && treadmill && data.sample_distance !== null && <section className="panel detail-panel">
            <h3>Distància registrada a les mostres</h3>
            <p>{fmt(data.sample_distance, 2)} m</p>
            <p className="small muted">FIT · últim valor de <code>record.distance</code></p>
          </section>}
          {renderCharts(series)}
          {tables.map((table) => <FieldTable key={table.id} path={path} table={table} />)}
        </section>;
      })}
    </>}
  </div>;
}
