import { useMemo, useState } from "react";
import { Activity, CalendarClock, ChevronLeft, Database, Download, FileArchive, FileDown,
  Gauge, HeartPulse, Layers, LayoutDashboard, Settings2, Timer, Wind, Zap } from "lucide-react";
import { activityDuration, activityName, type GarminActivity } from "./garmin";
import { dateFmt, fmt } from "./data";
import { ErrorBox, Heading, Loading, useLoad } from "./ui";
import { useSport } from "./sport";
import { MetricTile } from "./workout-metrics";
import { CategoryTables, exportPath, type Table } from "./garmin-tables";
import { HeartZones, SeriesChart, type Series, type Zone } from "./garmin-charts";

type Details = {
  activity: GarminActivity;
  manual_distance: boolean;
  sample_distance: number | null;
  summary: Record<string, { value: number } | undefined>;
  charts: Series[];
  zones: Zone[];
  movement: Record<string, { duration: number } | undefined>;
  respiration: { value: number } | null;
  tables: Table[];
};

const categories = [
  ["session", "Dades generals de la sessió", CalendarClock],
  ["heart", "Freqüència cardíaca i respiració", HeartPulse],
  ["movement", "Moviment i dinàmica de cursa", Gauge],
  ["power", "Potència i esforç", Zap],
  ["laps", "Voltes, trams i sèries", Layers],
  ["samples", "Mostres temporals", Activity],
  ["technical", "Dades tècniques", Settings2],
] as const;
const movementLabels = { rwd_walk: "Caminar", rwd_run: "Córrer", rwd_stand: "Aturat" };
const tabs = [
  ["Resum", LayoutDashboard], ["Cor i respiració", HeartPulse], ["Ritme i moviment", Gauge],
  ["Potència i dinàmica de cursa", Activity], ["Totes les dades de Garmin", Database],
] as const;

export function GarminDetail({ identifier }: { identifier: string }) {
  const path = `/workouts/${encodeURIComponent(identifier)}/garmin`;
  const { athleteId } = useSport();
  const { data, error } = useLoad<Details>(path);
  const [tab, setTab] = useState<string>("Resum");
  const [range, setRange] = useState<[number, number] | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  // El cursor compartit canvia a cada moviment. Les taules no depenen del cursor.
  const categoryTables = useMemo(() => {
    const group = (key: string) => key === "sets" ? "laps" : key;
    return (data?.tables ?? []).map(table => ({
      ...table, category: group(table.category),
      fields: Object.fromEntries(Object.entries(table.fields).map(([key, field]) =>
        [key, { ...field, category: group(field.category ?? table.category) }])),
    }));
  }, [data?.tables]);
  const sections = useMemo(() => categories.filter(([key]) => categoryTables.some(table =>
    table.count === 1 ? Object.values(table.fields).some(field => field.category === key)
      : table.category === key) || data?.charts.some(chart => chart.category === key)), [categoryTables, data?.charts]);
  if (error) return <ErrorBox text={error} />;
  if (!data) return <Loading />;
  const treadmill = data.activity.category === "treadmill";
  const available = treadmill ? tabs : [tabs[0], tabs[1], tabs[4]];
  const max = Math.max(1, Math.ceil(data.summary.duration_s?.value ?? 0),
    ...data.charts.map(chart => chart.points.at(-1)?.[0] ?? 0));
  const timeline = {
    start: range?.[0] ?? 0, end: range?.[1] ?? max, selected, select: setSelected, zoomed: range !== null,
    zoom: (interval: [number, number] | null) => { setRange(interval); setSelected(null); },
  };
  const all = tab === tabs[4][0];
  const renderCharts = (charts: Series[]) => charts.map(chart =>
    <SeriesChart key={chart.title} chart={chart} timeline={timeline} technical={all}/>);
  const summaryKeys = treadmill
    ? ["duration_s", "distance_m", "hr_avg_bpm", "speed_avg_kmh", "speed_max_kmh", "hr_max_bpm"]
    : ["duration_s", "calories_kcal", "hr_avg_bpm", "hr_max_bpm"];
  const manual = "Distància de la cinta introduïda manualment al rellotge";
  const movement = <section className="panel movement-summary">
    <h3><Gauge size={20}/> Classificació del moviment de Garmin</h3>
    <dl>{Object.entries(movementLabels).map(([kind, label]) => <div key={kind}>
      <dt>{label}</dt><dd>{activityDuration(data.movement[kind]?.duration ?? null)}</dd>
    </div>)}</dl>
    <p className="small muted">«Aturat» pot incloure moments en què caminaves.</p>
  </section>;
  const heart = <>
    <HeartZones zones={data.zones}/>
    {!data.charts.some(chart => chart.title === "Respiració") && <section className="panel respiration">
      <h3><Wind size={20}/> Respiració</h3>
      <p>{data.respiration ? `${fmt(data.respiration.value)} respiracions/min` : "No registrada"}</p>
    </section>}
  </>;
  const chartGroups = data.charts.filter(chart => tab === tabs[1][0] ? chart.category === "heart"
    : tab === tabs[2][0] ? ["Velocitat estimada", "Distància a les mostres"].includes(chart.title)
    : chart.category === "power" || ["Cadència", "Longitud del pas", "Contacte amb el terra",
        "Oscil·lació vertical", "Ràtio vertical"].includes(chart.title));
  return <div className="garmin-workout">
    <a href="#/workouts" className="back-link"><ChevronLeft size={16}/>Entrenaments</a>
    <Heading eyebrow={treadmill ? "Cinta · Garmin Connect" : "Força · Garmin Connect"}
      title={activityName(data.activity)}
      description={data.activity.started_local
        ? `${dateFmt(data.activity.started_local.slice(0, 10))} · ${data.activity.started_local.slice(11, 16)}` : undefined}/>
    <nav className="garmin-detail-tabs" aria-label="Detall de Garmin">
      {available.map(([name, Icon]) => <button type="button" key={name}
        aria-current={tab === name ? "page" : undefined} onClick={() => { setTab(name); setSelected(null); }}>
        <Icon size={19}/>{name}
      </button>)}
    </nav>
    {tab === "Resum" ? <>
      <h2 className="sr-only">Resum</h2>
      <dl className="garmin-metrics">{summaryKeys.map(key =>
        <MetricTile key={key} name={key} value={data.summary[key]?.value}
          note={key === "distance_m" && data.manual_distance ? manual : undefined}/>)}</dl>
    </> : all ? <>
      <div className="actions garmin-export">
        <a className="button primary" href={exportPath(path, "json", athleteId)} download><Download size={17}/>JSON complet per a l’entrenador</a>
        <a className="button secondary" href={exportPath(path, "zip", athleteId)} download><FileArchive size={17}/>Totes les taules CSV (ZIP)</a>
        <a className="button secondary" href={exportPath(path, "fit", athleteId)} download><FileDown size={17}/>FIT original</a>
      </div>
      <nav className="garmin-index" aria-label="Índex de dades">
        {sections.map(([key, title, Icon]) => <button key={key} onClick={() => {
          const heading = document.getElementById("data-" + key);
          heading?.focus({ preventScroll: true });
          heading?.scrollIntoView({ block: "start" });
        }}><Icon size={18}/>{title}</button>)}
      </nav>
      {sections.map(([category, title, Icon]) => <section key={category} className="garmin-data-category">
        <h2 tabIndex={-1} id={"data-" + category}><Icon size={21}/>{title}</h2>
        {category === "session" && treadmill && <dl className="garmin-metrics">
          <MetricTile name="distance_m" value={data.summary.distance_m?.value} note={data.manual_distance ? manual : "Total de Garmin"}/>
          <div className="metric-tile tone-blue"><dt><Timer size={18}/> Distància a les mostres</dt>
            <dd>{fmt(data.sample_distance, 2)} <small>m</small></dd><dd className="metric-note">Últim valor de record.distance</dd></div>
        </dl>}
        {category === "heart" && heart}
        {category === "movement" && treadmill && movement}
        {renderCharts(data.charts.filter(chart => chart.category === category))}
        <CategoryTables tables={categoryTables} category={category} title={title} path={path}/>
      </section>)}
    </> : <>
      {chartGroups.length > 0 && <p className="small muted">Toca un punt per consultar-lo o arrossega per ampliar el mateix tram a tots els gràfics.</p>}
      {renderCharts(chartGroups)}
      {tab === tabs[1][0] && heart}
      {tab === tabs[2][0] && movement}
      {tab === tabs[3][0] && !chartGroups.length && <p>No hi ha mostres de potència ni de dinàmica de cursa.</p>}
    </>}
  </div>;
}
