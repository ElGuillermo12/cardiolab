import { useState } from "react";
import { GarminDetail } from "./garmin-detail";
import {
  Plus,
  CalendarDays,
  List,
  ChevronLeft,
  ChevronRight,
  ArrowUpDown,
  Pencil,
  Trash2,
  Weight,
  Download,
  X,
} from "lucide-react";
import {
  api,
  dateFmt,
  fmt,
  formatMetric,
  formatMetricValue,
  formatTarget,
  go,
  labels,
  metrics,
  shortDate,
  today,
  type Entry,
  type Doc,
  type PlannedSegment,
  type Segment,
} from "./data";
import {
  useLoad,
  ErrorBox,
  Loading,
  Heading,
  Stat,
  SessionCard,
  Empty,
  ExportMenu,
  Plot,
  Assessment,
} from "./ui";
import { useSport, withAthlete, workoutPath } from "./sport";
export function WeightForm({
  close,
  done,
}: {
  close: () => void;
  done: () => void;
}) {
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [id] = useState(crypto.randomUUID());
  return (
    <div className="modal-backdrop">
      <section
        className="modal panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="weight-title"
      >
        <button
          className="icon-button close"
          onClick={close}
          aria-label="Tanca el formulari"
        >
          <X />
        </button>
        <h2 id="weight-title">Registra el pes</h2>
        <p className="muted">Una mesura més per seguir la teva evolució.</p>
        <ErrorBox text={error} />
        <form
          noValidate
          onSubmit={async (e) => {
            e.preventDefault();
            setBusy(true);
            setError("");
            const f = new FormData(e.currentTarget);
            try {
              await api("/weights", {
                method: "POST",
                body: JSON.stringify({
                  id,
                  date: f.get("date"),
                  kg: Number(f.get("kg")),
                }),
              });
              done();
              close();
            } catch (e: any) {
              setError(e.message);
            } finally {
              setBusy(false);
            }
          }}
        >
          <label>
            Data
            <input
              type="date"
              name="date"
              defaultValue={today()}
              max={today()}
            />
          </label>
          <label>
            Pes (kg)
            <input
              name="kg"
              type="number"
              step="0.1"
              min="20"
              max="400"
              autoFocus
            />
          </label>
          <button className="primary" disabled={busy}>
            {busy ? "Desant…" : "Desa el pes"}
          </button>
        </form>
      </section>
    </div>
  );
}
export function Home({ user, refresh }: { user: any; refresh: () => void }) {
  const { readOnly, athleteId } = useSport();
  const [weigh, setWeigh] = useState(false);
  const { data: entries, error } = useLoad<Entry[]>("/workouts");
  const { data: stats, error: statsError } = useLoad<any>("/statistics");
  const last = entries?.[0];
  const evolution = stats?.evolution || [];
  return (
    <>
      <Heading
        eyebrow="El teu quadern d’entrenament"
        title={readOnly ? "Resum esportiu" : `Hola, ${user.first_name || user.username}.`}
        description="Observa d’on vens. Dona context al següent pas."
        action={!readOnly && (
          <a className="button primary" href="#/register">
            <Plus size={18} />
            Registra una sessió
          </a>
        )}
      />
      <ErrorBox text={error} />
      <ErrorBox
        text={statsError && `No s’han pogut carregar les estadístiques. ${statsError}`}
      />
      <div className="dashboard-stats">
        <Stat
          label="Sessions dels últims 90 dies"
          value={fmt(stats?.volume.sessions, 0)}
          note="Cada sessió forma part del teu recorregut."
        />
        <Stat
          label="Temps acumulat"
          value={fmt(
            stats?.volume.duration_s == null
              ? null
              : stats.volume.duration_s / 60,
          )}
          unit="min"
          note={`${stats?.volume.duration_s_coverage ?? 0} sessions amb durada`}
        />
        <Stat
          label="Distància acumulada"
          value={fmt(
            stats?.volume.distance_m == null
              ? null
              : stats.volume.distance_m / 1000,
            2,
          )}
          unit="km"
          note={`${stats?.volume.distance_m_coverage ?? 0} sessions amb distància`}
        />
      </div>
      <section aria-labelledby="latest-workout-title">
        <div className="section-heading">
          <h2 id="latest-workout-title">Últim entrenament</h2>
        </div>
        {!entries ? (
          <Loading />
        ) : last ? (
          <SessionCard entry={last} />
        ) : (
          <div className="panel">
            <Empty title="El primer pas comença aquí">
              {readOnly ? "Encara no hi ha cap entrenament registrat." : "Registra una sessió manualment o puja un JSON amb les teves dades."}
            </Empty>
            {!readOnly && <a className="button secondary empty-action" href="#/register">Registra una sessió</a>}
          </div>
        )}
      </section>
      <div className="two-col">
        <Plot
          title="Temps per sessió"
          labels={evolution.map((d: any) => shortDate(d.date))}
          series={[
            {
              label: "Durada",
              data: evolution.map((d: any) =>
                d.duration_s == null ? null : d.duration_s / 60,
              ),
            },
          ]}
          unit="min"
          onPoint={(i) => go(workoutPath(evolution[i].id, athleteId))}
          note="Últims 90 dies. Els buits indiquen dades no registrades."
        />
        <Plot
          title="Distància per sessió"
          labels={evolution.map((d: any) => shortDate(d.date))}
          series={[
            {
              label: "Distància",
              data: evolution.map((d: any) =>
                d.distance_m == null ? null : d.distance_m / 1000,
              ),
              color: "#13a38b",
            },
          ]}
          unit="km"
          onPoint={(i) => go(workoutPath(evolution[i].id, athleteId))}
          note="Últims 90 dies. Les distàncies poden provenir de fonts diferents."
        />
      </div>
      <aside
        className="weight-card panel toolbar"
        aria-labelledby="home-weight-title"
      >
        <div className="weight-summary">
          <div className="icon-tile" aria-hidden="true">
            <Weight size={22} />
          </div>
          <div>
            <h2 id="home-weight-title">Últim pes registrat</h2>
            {user.last_weight ? (
              <>
                <p className="weight-value">
                  {fmt(user.last_weight.kg)} <span>kg</span>
                </p>
                <p className="muted small">{dateFmt(user.last_weight.date)}</p>
              </>
            ) : (
              <p className="muted small">{readOnly ? "Encara no hi ha cap pes registrat." : "Encara no has registrat cap pes."}</p>
            )}
          </div>
        </div>
        <div className="weight-actions">
          {!readOnly && <button className="secondary" onClick={() => setWeigh(true)}>
            <Plus size={16} />
            Registra el pes
          </button>}
          <p className="small muted">Consulta’n l’evolució a Estadístiques.</p>
        </div>
      </aside>
      {!readOnly && weigh && (
        <WeightForm close={() => setWeigh(false)} done={refresh} />
      )}
    </>
  );
}
export function PeriodFilters({
  start,
  end,
  setStart,
  setEnd,
}: {
  start: string;
  end: string;
  setStart: (v: string) => void;
  setEnd: (v: string) => void;
}) {
  function quick(kind: string) {
    const d = new Date(),
      e = today();
    if (kind === "all") {
      setStart("");
      setEnd("");
      return;
    }
    if (kind === "7" || kind === "30")
      d.setDate(d.getDate() - Number(kind) + 1);
    if (kind === "month") d.setDate(1);
    if (kind === "year") {
      d.setMonth(0);
      d.setDate(1);
    }
    setStart(
      `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`,
    );
    setEnd(e);
  }
  return (
    <div className="filter-panel">
      <div className="quick-filters">
        {[
          ["all", "Tot"],
          ["7", "Últims 7 dies"],
          ["30", "Últims 30 dies"],
          ["month", "Aquest mes"],
          ["year", "Aquest any"],
        ].map(([v, t]) => (
          <button className="chip" key={v} onClick={() => quick(v)}>
            {t}
          </button>
        ))}
      </div>
      <div className="date-filters">
        <label>
          Des de
          <input
            type="date"
            value={start}
            onChange={(e) => setStart(e.target.value)}
          />
        </label>
        <label>
          Fins a
          <input
            type="date"
            value={end}
            onChange={(e) => setEnd(e.target.value)}
          />
        </label>
      </div>
    </div>
  );
}
export function History() {
  const { readOnly } = useSport();
  const [mode, setMode] = useState("list"),
    [order, setOrder] = useState("desc"),
    [start, setStart] = useState(""),
    [end, setEnd] = useState(""),
    [month, setMonth] = useState(today().slice(0, 7)),
    [day, setDay] = useState("");
  const params = new URLSearchParams({ order });
  if (start) params.set("start", start);
  if (end) params.set("end", end);
  const { data: entries, error } = useLoad<Entry[]>("/workouts?" + params);
  const filtered = entries?.filter(
    (e) =>
      mode !== "calendar" ||
      (day
        ? e.document.local_date === day
        : e.document.local_date.startsWith(month)),
  );
  const exportParams = new URLSearchParams(params);
  if (mode === "calendar") {
    if (day) exportParams.set("day", day);
    else {
      const mStart = month + "-01",
        mEnd =
          month +
          "-" +
          new Date(
            Number(month.slice(0, 4)),
            Number(month.slice(5)),
            0,
          ).getDate();
      exportParams.set("start", start && start > mStart ? start : mStart);
      exportParams.set("end", end && end < mEnd ? end : mEnd);
    }
  }
  const exportStart = exportParams.get("start"),
    exportEnd = exportParams.get("end"),
    exportDay = exportParams.get("day");
  const exportUnavailable = Boolean(
    (exportStart && exportEnd && exportStart > exportEnd) ||
    (exportDay &&
      ((exportStart && exportDay < exportStart) ||
        (exportEnd && exportDay > exportEnd))),
  );
  const year = Number(month.slice(0, 4)),
    m = Number(month.slice(5));
  const offset = (new Date(year, m - 1, 1).getDay() + 6) % 7,
    days = new Date(year, m, 0).getDate();
  function moveMonth(n: number) {
    const d = new Date(year, m - 1 + n, 1);
    setMonth(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`);
    setDay("");
  }
  return (
    <>
      <Heading
        eyebrow="El teu recorregut"
        title="Entrenaments"
        description="El pla, els resultats i el context de cada sessió."
        action={!readOnly && (
          <a className="button primary" href="#/register">
            <Plus size={18} />
            Registra una sessió
          </a>
        )}
      />
      <div className="panel history-controls">
        <div className="toolbar">
          <div className="segmented">
            <button
              className={mode === "list" ? "active" : ""}
              onClick={() => {
                setMode("list");
                setDay("");
              }}
            >
              <List size={16} />
              Cronològic
            </button>
            <button
              className={mode === "calendar" ? "active" : ""}
              onClick={() => setMode("calendar")}
            >
              <CalendarDays size={16} />
              Calendari
            </button>
          </div>
          <div className="actions">
            <ExportMenu url="/export" label="Exporta-ho tot" />
            <ExportMenu
              url={"/export?" + exportParams}
              label="Exporta el filtre actual"
              disabledBy={exportUnavailable ? "empty-export-range" : undefined}
            />
          </div>
        </div>
        {exportUnavailable && (
          <p id="empty-export-range" className="small muted">
            No es pot exportar el filtre actual perquè les dates seleccionades no coincideixen.
          </p>
        )}
        <PeriodFilters
          start={start}
          end={end}
          setStart={(v) => {
            setStart(v);
            setDay("");
          }}
          setEnd={(v) => {
            setEnd(v);
            setDay("");
          }}
        />
      </div>
      <ErrorBox text={error} />
      {mode === "calendar" && (
        <section className="calendar panel">
          <div className="toolbar">
            <h2>Calendari mensual</h2>
            <div className="actions">
              <button
                className="icon-button"
                onClick={() => moveMonth(-1)}
                aria-label="Mes anterior"
              >
                <ChevronLeft />
              </button>
              <label className="sr-only" htmlFor="month">
                Mes
              </label>
              <input
                id="month"
                type="month"
                value={month}
                onChange={(e) => {
                  if (e.target.value) setMonth(e.target.value);
                  setDay("");
                }}
              />
              <button
                className="icon-button"
                onClick={() => moveMonth(1)}
                aria-label="Mes següent"
              >
                <ChevronRight />
              </button>
            </div>
          </div>
          <div className="calendar-grid">
            {["Dl", "Dt", "Dc", "Dj", "Dv", "Ds", "Dg"].map((d) => (
              <span className="weekday" key={d}>
                {d}
              </span>
            ))}
            {Array.from({ length: offset }, (_, i) => (
              <span key={"gap" + i} />
            ))}
            {Array.from({ length: days }, (_, i) => {
              const date = month + "-" + String(i + 1).padStart(2, "0"),
                count =
                  entries?.filter((e) => e.document.local_date === date)
                    .length || 0;
              return (
                <button
                  key={date}
                  className={`${date === day ? "selected" : ""} ${date === today() ? "today" : ""}`}
                  aria-pressed={day === date}
                  aria-label={`${dateFmt(date)}: ${count} sessions`}
                  onClick={() => setDay(day === date ? "" : date)}
                >
                  <span>{i + 1}</span>
                  {count > 0 && (
                    <span className="calendar-count">
                      {count}
                      <span className="desktop-only">
                        {" "}
                        {count === 1 ? "sessió" : "sessions"}
                      </span>
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        </section>
      )}
      <div className="section-heading">
        <h2>
          {mode === "calendar" && day ? dateFmt(day) : "Sessions registrades"}{" "}
          <span className="count">{filtered?.length ?? 0}</span>
        </h2>
        <button
          className="text-button"
          onClick={() => setOrder(order === "desc" ? "asc" : "desc")}
        >
          <ArrowUpDown size={16} />
          {order === "desc" ? "Més recents primer" : "Més antigues primer"}
        </button>
      </div>
      {!entries && !error ? (
        <Loading />
      ) : filtered?.length ? (
        <div className="session-list">
          {filtered.map((e) => (
            <SessionCard key={e.document.id} entry={e} />
          ))}
        </div>
      ) : (
        !error && (
          <Empty title="No hi ha sessions en aquest període">
            {readOnly ? "Canvia les dates per consultar altres entrenaments." : "Canvia les dates o registra un entrenament nou."}
          </Empty>
        )
      )}
    </>
  );
}
function MetricRows({ keys, entry }: { keys: string[]; entry: Entry }) {
  return (
    <div className="metric-rows">
      {keys.map((key) => {
        const metric = entry.document.resultado.metrics[key],
          target = entry.document.plan?.targets[key],
          c = entry.comparisons[key];
        return (
          <div
            className={`metric-row ${target ? "with-target" : ""}`}
            key={key}
          >
            <div>
              <span className="field-caption">Mètrica</span>
              <strong>{metrics[key][0]}</strong>
            </div>
            <div>
              <span className="field-caption">Resultat</span>
              <strong>{formatMetric(entry.document, key)}</strong>
              {metric && (
                <small className="muted">
                  {labels[metric.source]} · {labels[metric.kind]}
                  {metric.file && ` · ${metric.file}`}
                </small>
              )}
              {!!metric?.alternatives?.length && (
                <details>
                  <summary>Altres fonts</summary>
                  {metric.alternatives.map((a, i) => (
                    <p className="small" key={i}>
                    {formatMetricValue(key, a.value, true)} · {labels[a.source]}
                      {a.file && ` · ${a.file}`}
                    </p>
                  ))}
                </details>
              )}
            </div>
            {target && (
              <>
                <div>
                  <span className="field-caption">Objectiu</span>
                  <strong>{formatTarget(key, target)}</strong>
                  <small className="muted">{labels[target.rule]}</small>
                </div>
                <div className={c?.status || "neutral"}>
                  <span className="field-caption">Diferència</span>
                  <strong>{formatMetricValue(key, c?.difference, true)}</strong>
                  <small>{c?.label || "No registrat"}</small>
                </div>
              </>
            )}
          </div>
        );
      })}
    </div>
  );
}
function TextRow({ label, value }: { label: string; value?: string | null }) {
  return (
    <div className="text-row">
      <span className="muted">{label}</span>
      <p className="prewrap">{value || "No registrat"}</p>
    </div>
  );
}
export function Detail({ identifier }: { identifier: string }) {
  const { athleteId, readOnly } = useSport();
  const { data: entry, error } = useLoad<Entry>("/workouts/" + identifier);
  const [confirm, setConfirm] = useState(false),
    [deleteError, setDeleteError] = useState(""),
    [image, setImage] = useState<{ id: string; name: string } | null>(null);
  if (error) return <ErrorBox text={error} />;
  if (!entry) return <Loading />;
  if (entry.garmin_import) return <GarminDetail key={`${athleteId}-${identifier}`} identifier={identifier} />;
  const d = entry.document;
  const category = (title: string, keys: string[]) => (
    <section className="panel detail-panel">
      <h2>{title}</h2>
      <MetricRows keys={keys} entry={entry} />
    </section>
  );
  const samples =
    d.resultado.samples.hr_avg_bpm || d.resultado.samples.hr_max_bpm || [];
  const points = samples.flatMap((s) =>
    s.gap_before ? [{ ...s, value: null }, s] : [s],
  );
  const plannedSegments = d.plan?.segments ?? [];
  const plannedIds = new Set(plannedSegments.map((segment) => segment.id));
  const segmentRows: {
    planned: PlannedSegment | null;
    actual: Segment | null;
  }[] = [];
  for (const planned of plannedSegments) {
    const linked = d.resultado.segments.filter(
      (segment) => segment.planned_id === planned.id,
    );
    if (!linked.length) segmentRows.push({ planned, actual: null });
    for (const actual of linked) segmentRows.push({ planned, actual });
  }
  for (const actual of d.resultado.segments) {
    if (!actual.planned_id || !plannedIds.has(actual.planned_id)) {
      segmentRows.push({ planned: null, actual });
    }
  }
  return (
    <>
      <a href="#/workouts" className="back-link">
        <ChevronLeft size={16} />
        Entrenaments
      </a>
      <Heading
        eyebrow={labels[d.modality || "treadmill"]}
        title={dateFmt(d.local_date)}
        description={d.plan?.objective || "Objectiu no registrat"}
        action={
          <div className="actions">
            {!readOnly && <a
              className="button secondary"
              href={`#/workouts/${identifier}/edit`}
            >
              <Pencil size={16} />
              Edita
            </a>}
            <ExportMenu url={`/workouts/${identifier}/export`} />
            {!readOnly && <button className="danger-button" onClick={() => setConfirm(true)}>
              <Trash2 size={16} />
              Suprimeix
            </button>}
          </div>
        }
      />
      <Assessment entry={entry} />
      <section className="panel detail-panel">
        <h2>Dades generals</h2>
        <div className="two-col">
          <TextRow
            label="Data"
            value={`${dateFmt(d.local_date)}${d.local_time ? " · " + d.local_time : ""}`}
          />
          <TextRow label="Estat" value={labels[d.status]} />
        </div>
        <TextRow label="Procedència de la data" value={d.date_source} />
        <MetricRows
          keys={["duration_s", "distance_m", "calories_kcal"]}
          entry={entry}
        />
      </section>
      <section className="panel detail-panel">
        <h2>Pla i execució</h2>
        <TextRow label="Objectiu" value={d.plan?.objective} />
        <TextRow label="Descripció" value={d.plan?.description} />
        <TextRow label="Indicacions" value={d.plan?.instructions} />
        <TextRow label="Resum de canvis" value={d.resultado.changes} />
        <h3>Trams previstos i realitzats</h3>
        {segmentRows.length ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Tram previst i objectius</th>
                  <th>Tram realitzat</th>
                  <th>Inici–final (min)</th>
                  <th>Velocitat (km/h)</th>
                  <th>Pendent (%)</th>
                  <th>FC (bpm)</th>
                  <th>Font i evidència</th>
                </tr>
              </thead>
              <tbody>
                {segmentRows.map(({ planned, actual }) => (
                  <tr key={actual ? `realitzat-${actual.id}` : `previst-${planned?.id}`}>
                    <td>
                      {planned ? (
                        <>
                          <strong>{planned.id} · {labels[planned.activity]}</strong>
                          {planned.description && <p>{planned.description}</p>}
                          {Object.entries(planned.targets).map(([key, target]) =>
                            target && (
                              <p key={key}>{metrics[key][0]}: {formatTarget(key, target)}</p>
                            ),
                          )}
                        </>
                      ) : "No registrat"}
                    </td>
                    {actual ? (
                      <>
                        <td>{actual.id} · {labels[actual.activity]}</td>
                        <td>{fmt(actual.start_s / 60)}–{fmt(actual.end_s / 60)}</td>
                        <td>{fmt(actual.speed_kmh)}</td>
                        <td>{fmt(actual.incline_pct)}</td>
                        <td>{fmt(actual.hr_avg_bpm)}</td>
                        <td>
                          {labels[actual.source]}
                          {actual.evidence && ` · ${actual.evidence}`}
                        </td>
                      </>
                    ) : (
                      <td colSpan={6}>No registrat</td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="muted">No registrat</p>
        )}
      </section>
      <section className="panel detail-panel">
        <h2>Freqüència cardíaca</h2>
        <MetricRows keys={["hr_avg_bpm", "hr_max_bpm"]} entry={entry} />
        <h3>Recuperació cardíaca</h3>
        {d.resultado.recovery.length ? (
          d.resultado.recovery.map((r, i) => (
            <p key={i}>
              {r.protocol} · Als {fmt(r.after_s)} s · Descens: {fmt(r.drop_bpm)}{" "}
              bpm · FC: {fmt(r.hr_bpm)} bpm · {labels[r.source]}
            </p>
          ))
        ) : (
          <p className="muted">No registrat</p>
        )}
      </section>
      <Plot
        title="FC durant la sessió"
        xValues={points.map((p) => p.time_s / 60)}
        labels={points.map((p) => `${fmt(p.time_s / 60)} min`)}
        series={[
          {
            label: "Freqüència cardíaca",
            data: points.map((p) => p.value),
            color: "#df6473",
          },
        ]}
        unit="bpm"
        note={
          points.length
            ? "Temps transcorregut. Els talls corresponen a buits coneguts; no s’interpolen mostres."
            : "No hi ha mostres temporals de freqüència cardíaca. Les captures, si n’hi ha, són als fitxers adjunts."
        }
      />
      {category("Velocitat, ritme i pendent", [
        "speed_avg_kmh",
        "speed_max_kmh",
        "pace_avg_s_km",
        "pace_best_s_km",
        "incline_max_pct",
        "elevation_gain_m",
      ])}
      {Object.entries(d.resultado.samples)
        .filter(([k]) => !["hr_avg_bpm", "hr_max_bpm"].includes(k))
        .map(([k, series]) => {
          const p = series.flatMap((s) =>
            s.gap_before ? [{ ...s, value: null }, s] : [s],
          );
          return (
            <Plot
              key={k}
              title={`${metrics[k][0]} durant la sessió`}
              xValues={p.map((s) => s.time_s / 60)}
              labels={p.map((s) => `${fmt(s.time_s / 60)} min`)}
              series={[{ label: metrics[k][0], data: p.map((s) => s.value) }]}
              unit={metrics[k][1]}
              note="Mostres temporals registrades; els buits es conserven."
            />
          );
        })}
      {category("Dinàmica de cursa", [
        "cadence_spm",
        "stride_m",
        "vertical_oscillation_cm",
        "ground_contact_ms",
        "vertical_ratio_pct",
      ])}
      {category("Estimacions de Garmin", [
        "aerobic_effect",
        "anaerobic_effect",
        "recovery_s",
      ])}
      <section className="panel detail-panel">
        <h2>Observacions, valoració i fitxers adjunts</h2>
        <TextRow label="Canvis i incidències" value={d.resultado.changes} />
        <TextRow label="Observacions" value={d.resultado.observations} />
        <TextRow label="Anàlisi breu" value={d.resultado.assessment?.text} />
        <h3>Fitxers adjunts</h3>
        {entry.attachments.length ? (
          <div className="attachments">
            {entry.attachments.map((a) => (
              <div className="attachment" key={a.id}>
                {a.mime.startsWith("image/") && (
                  <button
                    className="image-button"
                    onClick={() => setImage({ id: a.id!, name: a.filename })}
                  >
                    <img
                      src={withAthlete(`/api/attachments/${a.id}?inline=true`, athleteId)}
                      alt={a.filename}
                    />
                  </button>
                )}
                <strong>{a.filename}</strong>
                <span className="muted small">
                  {a.role === "original" ? "JSON original · " : ""}
                  {fmt(a.size / 1024)} KiB
                </span>
                <a
                  className="text-link"
                  href={withAthlete(`/api/attachments/${a.id}`, athleteId)}
                  download
                >
                  <Download size={15} />
                  Descarrega
                </a>
              </div>
            ))}
          </div>
        ) : (
          <p className="muted">No registrat</p>
        )}
      </section>
      {!readOnly && confirm && (
        <div className="modal-backdrop">
          <section
            className="modal panel"
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="delete-title"
          >
            <h2 id="delete-title">Vols suprimir aquesta sessió?</h2>
            <p>
              Se suprimiran la sessió i els vincles amb els seus fitxers.
              Aquesta acció no es pot desfer.
            </p>
            <ErrorBox text={deleteError} />
            <div className="actions">
              <button
                className="secondary"
                autoFocus
                onClick={() => setConfirm(false)}
              >
                Cancel·la
              </button>
              <button
                className="danger-button"
                onClick={async () => {
                  try {
                    await api(
                      "/workouts/" + identifier + "?revision=" + entry.revision,
                      { method: "DELETE" },
                    );
                    go("/workouts");
                  } catch (e: any) {
                    setDeleteError(e.message);
                  }
                }}
              >
                Suprimeix la sessió
              </button>
            </div>
          </section>
        </div>
      )}
      {image && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label="Captura ampliada"
        >
          <div className="lightbox">
            <button
              className="button secondary"
              onClick={() => setImage(null)}
              autoFocus
            >
              <X size={18} />
              Tanca la captura
            </button>
            <img
              src={withAthlete(`/api/attachments/${image.id}?inline=true`, athleteId)}
              alt={image.name}
            />
          </div>
        </div>
      )}
    </>
  );
}
