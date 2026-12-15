import { MetricTile } from "./workout-metrics";
import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { Download, Route, Footprints, Dumbbell, Mountain, FileQuestion } from "lucide-react";
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  Title,
  Tooltip,
  Legend,
  Filler,
} from "chart.js";
import { Line, Bar } from "react-chartjs-2";
import {
  api,
  ApiError,
  dateFmt,
  fmt,
  formatDuration,
  formatMetric, formatMetricValue,
  formatTarget,
  go,
  labels,
  metrics,
  type Entry,
} from "./data";
import { useSport, withAthlete, workoutPath } from "./sport";
ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  Title,
  Tooltip,
  Legend,
  Filler,
);
export function useLoad<T>(path: string | null, version = 0) {
  const { athleteId, onDenied } = useSport();
  const [data, setData] = useState<T | null>(null),
    [error, setError] = useState("");
  useEffect(() => {
    let live = true;
    setData(null);
    setError("");
    if (path === null) return;
    const request = new AbortController();
    api(withAthlete(path, athleteId), { signal: request.signal })
      .then((d) => {
        if (live) setData(d);
      })
      .catch((e) => {
        if (live) {
          setError(e.message);
          if (e instanceof ApiError && (e.status === 403 || e.status === 404)) onDenied?.();
        }
      });
    return () => {
      live = false;
      request.abort();
    };
  }, [path, version, athleteId, onDenied]);
  return { data, error, setData };
}
export const ErrorBox = ({ text }: { text: string }) =>
  text ? (
    <div className="notice danger" role="alert">
      {text}
    </div>
  ) : null;
export const Loading = () => (
  <p className="muted" role="status">
    Carregant les dades…
  </p>
);
export function Empty({
  title = "Encara no hi ha sessions",
  children,
}: {
  title?: string;
  children?: ReactNode;
}) {
  return (
    <div className="empty">
      <FileQuestion size={30} />
      <h3>{title}</h3>
      <p>{children || "Quan registris un entrenament, el trobaràs aquí."}</p>
    </div>
  );
}
export function Heading({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        {eyebrow && <p className="eyebrow">{eyebrow}</p>}
        <h1>{title}</h1>
        {description && <p className="muted">{description}</p>}
      </div>
      {action}
    </div>
  );
}
export function ExportMenu({
  url,
  label = "Exporta",
  disabledBy,
}: {
  url: string;
  label?: string;
  disabledBy?: string;
}) {
  const { athleteId } = useSport();
  if (disabledBy) {
    return (
      <button
        type="button"
        className="secondary"
        disabled
        aria-describedby={disabledBy}
      >
        <Download size={16} />
        {label}
      </button>
    );
  }
  return (
    <details className="export-menu">
      <summary className="button secondary">
        <Download size={16} />
        {label}
      </summary>
      <div className="dropdown">
        {["csv", "json"].map((f) => (
          <a
            key={f}
            href={withAthlete(`/api${url}${url.includes("?") ? "&" : "?"}format=${f}`, athleteId)}
            download
          >
            {f.toUpperCase()}
          </a>
        ))}
      </div>
    </details>
  );
}
function DistanceIcon() {
  return <Route className="tone-distance" aria-hidden="true" size={18}
    style={{color:"var(--tone)",verticalAlign:"middle",marginRight:6}}/>;
}

export function Stat({
  label,
  value,
  unit,
  note,
}: {
  label: string;
  value: string;
  unit?: string;
  note?: string;
}) {
  return (
    <div className="stat panel">
      <p className="muted">{unit==="km" && <DistanceIcon/>}{label}</p>
      <div className="stat-value">
        {value} <span>{unit}</span>
      </div>
      {note && <p className="muted small">{note}</p>}
    </div>
  );
}
export function Assessment({ entry }: { entry: Entry }) {
  const a = entry.document.resultado.assessment;
  return (
    <div className={`assessment ${a?.status || "neutral"}`}>
      <span className="status-label">{labels[a?.status || "neutral"]}</span>
      {a?.text || "No hi ha cap valoració registrada."}
    </div>
  );
}
export function SessionCard({ entry }: { entry: Entry }) {
  const { athleteId } = useSport();
  const strength = entry.document.modality === "strength";
  const Icon = strength ? Dumbbell : entry.document.modality === "outdoor" ? Mountain : Footprints;
  const d = entry.document,
    targets = Object.entries(d.plan?.targets || {}).filter(([, t]) => t);
  return (
    <article className="session-card panel">
      <a
        className="card-link"
        href={"#" + workoutPath(d.id, athleteId)}
        aria-label={`Consulta la sessió del ${dateFmt(d.local_date)}`}
      >
        <div className="card-top">
          <div className={strength ? "session-type tone-orange" : "session-type tone-violet"}>
            <span className="workout-icon"><Icon size={22} /></span>
            <div>
              <h3>{labels[d.modality || "treadmill"]}</h3>
              <span className="session-date">{dateFmt(d.local_date)}{d.local_time && ` · ${d.local_time.slice(0, 5)}`}</span>
            </div>
          </div>
          <span className={`badge ${d.status}`}>{labels[d.status]}</span>
        </div>
        <div className={d.plan ? "session-columns" : "compact-session"}>
          {d.plan && <div>
            <p className="eyebrow">Pla de la sessió</p>
            <h3>{d.plan?.objective || "Objectiu no registrat"}</h3>
            <p>{d.plan?.description || "No registrat"}</p>
            {d.plan?.instructions && (
              <p className="muted prewrap">{d.plan.instructions}</p>
            )}
            {targets.length > 0 && (
              <div className="target-list">
                {targets.map(([key, t]) => (
                  <span key={key}>
                    {metrics[key][0]}: {formatTarget(key, t!)}
                  </span>
                ))}
              </div>
            )}
          </div>}
          <div>
            {d.plan && <h4>Resultats generals</h4>}
            <dl className="results-grid">
              {["duration_s", strength ? "calories_kcal" : "distance_m", "hr_avg_bpm", "hr_max_bpm"].map(
                (key) => <MetricTile key={key} name={key} value={d.resultado.metrics[key]?.value} />,
              )}
            </dl>
            {targets.length > 0 && <h4>Resultats específics</h4>}
            {targets.length > 0 &&
              targets.map(([key]) => {
                const c = entry.comparisons[key];
                return (
                  <div
                    className={`specific ${c?.status || "neutral"}`}
                    key={key}
                  >
                    <span>
                      {metrics[key][0]} · {c?.value != null ? formatMetricValue(key,c.value,true) : formatMetric(d, key)}
                      {c?.reading?.kind === "calculated" && " · Càlcul"}
                    </span>
                    <small>{c?.label || "No registrat"}</small>
                  </div>
                );
              })
            }
          </div>
        </div>
        {d.resultado.assessment ? <Assessment entry={entry} /> :
          <p className="assessment-empty">Sense valoració</p>}
        <span className="sr-only">Obre el detall</span>
      </a>
    </article>
  );
}
export function Plot({
  title,
  labels: xs,
  series,
  bar = false,
  onPoint,
  unit = "",
  note,
  xValues,
}: {
  title: string;
  labels: string[];
  xValues?: number[];
  series: { label: string; data: (number | null)[]; color?: string }[];
  bar?: boolean;
  onPoint?: (index: number) => void;
  unit?: string;
  note?: string;
}) {
  const time = unit==="min" || unit==="min/km";
  const display = (v:number|null) => v==null ? "No registrat" : time
    ? formatDuration(v*60)+(unit==="min/km"?"/km":"") : fmt(v)+" "+unit;
  const distance = unit==="km";
  const [green,setGreen] = useState("#18764a");
  useEffect(()=>{
    if(!distance) return;
    const root=document.documentElement;
    const refresh=()=>setGreen(root.dataset.theme==="dark"?"#55c98a":"#18764a");
    const observer=new MutationObserver(refresh);
    observer.observe(root,{attributes:true,attributeFilter:["data-theme"]});
    refresh();
    return ()=>observer.disconnect();
  },[distance]);
  const colors = ["#6366f1", "#13a38b", "#e78e44"];
  const data = {
    labels: xs,
    datasets: series.map((s, i) => ({
      ...s,
      data: xValues ? s.data.map((y, j) => ({ x: xValues[j], y })) : s.data,
      borderColor: distance && series.length===1 ? green : s.color || colors[i % 3],
      backgroundColor: (distance && series.length===1 ? green : s.color || colors[i % 3]) + (bar ? "bb" : "19"),
      borderWidth: 2.5,
      pointRadius: 3,
      pointHoverRadius: 6,
      tension: xValues ? 0 : 0.2,
      fill: !bar && series.length === 1,
      spanGaps: false,
    })),
  };
  const options: any = {
    animation: false,
    responsive: true,
    maintainAspectRatio: false,
    locale: "ca-ES",
    interaction: { mode: "index", intersect: false },
    plugins: {
      legend: {
        display: series.length > 1,
        labels: { color: "#8290a5", font: { size: 13 } },
      },
      tooltip: {
        callbacks: {
          label: (c: any) => `${c.dataset.label}: ${display(c.parsed.y)}`,
        },
      },
    },
    scales: {
      x: {
        ...(xValues
          ? {
              type: "linear",
              title: {
                display: true,
                text: "Temps transcorregut (min)",
                color: "#8290a5",
              },
            }
          : {}),
        grid: { display: false },
        ticks: { color: "#8290a5", maxTicksLimit: 8 },
      },
      y: {
        beginAtZero: bar,
        grid: { color: "#8290a51c" },
        ticks: { color: "#8290a5", ...(time ? {callback:display, maxTicksLimit:5} : {}) },
        title: { display: !!unit && !time, text: unit, color: "#8290a5" },
      },
    },
    onClick: (_: any, elements: any[]) => {
      if (elements.length && onPoint) onPoint(elements[0].index);
    },
  };
  return (
    <section className="panel chart-panel">
      <h3>{distance && <DistanceIcon/>}{title}</h3>
      {xs.length && series.some((s) => s.data.some((v) => v !== null)) ? (
        <div
          className="chart"
          role="img"
          aria-label={`${title}. ${note || ""}`}
        >
          {bar ? (
            <Bar data={data as any} options={options} />
          ) : (
            <Line data={data as any} options={options} />
          )}
        </div>
      ) : (
        <Empty title="Encara no hi ha prou dades">
          Les dades disponibles apareixeran en aquest gràfic.
        </Empty>
      )}
      {note && <p className="muted small">{note}</p>}
      <details className="data-table">
        <summary>Consulta les dades del gràfic</summary>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Data o temps</th>
                {series.map((s) => (
                  <th key={s.label}>
                    {s.label}
                    {!time && unit && ` (${unit})`}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {xs.map((x, i) => (
                <tr key={i}>
                  <th>
                    {onPoint ? (
                      <button
                        className="text-button"
                        onClick={() => onPoint(i)}
                      >
                        {x}
                      </button>
                    ) : (
                      x
                    )}
                  </th>
                  {series.map((s) => (
                    <td key={s.label}>{time ? display(s.data[i]) : fmt(s.data[i])}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}
