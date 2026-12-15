import { Dumbbell, Footprints, Zap } from "lucide-react";
import { useState } from "react";
import {
  api,
  fmt,
  dateFmt,
  shortDate,
  go,
  labels,
  metrics,
  formatMetricValue,
  formatDuration,
  today,
  type Entry,
} from "./data";
import { Heading, ErrorBox, Loading, Stat, Plot, useLoad, Empty } from "./ui";
import { PeriodFilters } from "./sessions";
import { ProfileWeightHistory, WeightHistory } from "./weight-history";
import { useSport, workoutPath } from "./sport";
import { GarminSettings } from "./garmin";

export type SportProfile = {
  first_name: string;
  last_name: string;
  height_cm: number | null;
  last_weight: { kg: number; date: string } | null;
  sample_date: string | null;
};

export function CoachProfile({ refresh }: { refresh: () => void }) {
  const { data: profile, error } = useLoad<SportProfile>("/sport-profile");
  if (!profile) return error ? <ErrorBox text={error} /> : <Loading />;
  const name = [profile.first_name, profile.last_name].filter(Boolean).join(" ");
  const { height_cm, last_weight } = profile;
  return (
    <>
      <Heading title="Perfil esportiu" description={name || "Nom i cognoms pendents"} />
      <div className="two-col">
        <Stat
          label="Alçada"
          value={height_cm === null ? "No registrada" : fmt(height_cm)}
          unit={height_cm === null ? undefined : "cm"}
        />
        <Stat
          label="Pes actual"
          value={last_weight ? fmt(last_weight.kg) : "No registrat"}
          unit={last_weight ? "kg" : undefined}
          note={last_weight ? dateFmt(last_weight.date) : undefined}
        />
      </div>
      <ProfileWeightHistory refresh={refresh} />
    </>
  );
}

export function Profile({
  user,
  refresh,
  initial = false,
}: {
  user: any;
  refresh: () => void;
  initial?: boolean;
}) {
  const [error, setError] = useState(""),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false);
  return (
    <>
      <Heading
        eyebrow="El teu espai privat"
        title={initial ? "Completa el teu perfil" : "Dades d’usuari"}
        description={
          initial
            ? "Abans de començar, registra l’alçada i el primer pes."
            : "Dades del compte i mesures corporals."
        }
      />
      {!initial && <GarminSettings />}
      <ErrorBox text={error} />
      {message && (
        <p role="status" className="notice success">
          {message}
        </p>
      )}
      <div className={initial ? undefined : "two-col"}>
        <section className="panel detail-panel">
          <h2>Compte i mesures</h2>
          <form
            noValidate
            onSubmit={async (e) => {
              e.preventDefault();
              setError("");
              setBusy(true);
              const f = new FormData(e.currentTarget);
              try {
                await api("/me", {
                  method: "PUT",
                  body: JSON.stringify({
                    first_name: f.get("first_name"),
                    last_name: f.get("last_name"),
                    height_cm: Number(f.get("height_cm")),
                    initial_weight_kg: initial ? Number(f.get("kg")) : null,
                    date: initial ? f.get("date") : null,
                  }),
                });
                await refresh();
                setMessage("S’han desat les dades d’usuari.");
                if (initial) go("/");
              } catch (e: any) {
                setError(e.message);
              } finally {
                setBusy(false);
              }
            }}
          >
            <div className="form-grid">
              <label>
                Nom
                <input
                  name="first_name"
                  defaultValue={user.first_name}
                  autoComplete="given-name"
                />
              </label>
              <label>
                Cognoms
                <input
                  name="last_name"
                  defaultValue={user.last_name}
                  autoComplete="family-name"
                />
              </label>
            </div>
            <h3>Alçada i pes</h3>
            <label>
              Alçada (cm)
              <input
                name="height_cm"
                type="number"
                step="0.1"
                defaultValue={user.height_cm ?? ""}
              />
            </label>
            {initial ? (
              <>
                <label>
                  Pes inicial (kg)
                  <input name="kg" type="number" step="0.1" />
                </label>
                <label>
                  Data del pes
                  <input
                    type="date"
                    name="date"
                    defaultValue={today()}
                    max={today()}
                  />
                </label>
              </>
            ) : (
              <div className="profile-weight">
                <span className="muted">Últim pes registrat</span>
                <strong>
                  {fmt(user.last_weight?.kg)}
                  {user.last_weight ? " kg" : ""}
                </strong>
                <span>
                  {user.last_weight
                    ? dateFmt(user.last_weight.date)
                    : "No registrat"}
                </span>
              </div>
            )}
            <button className="primary" disabled={busy}>
              {busy ? "Desant…" : initial ? "Desa i comença" : "Desa les dades"}
            </button>
          </form>
        </section>
        {!initial && (
          <section className="panel detail-panel">
            <h2>Canvia la contrasenya</h2>
            <p className="muted">
              Caldrà tornar a iniciar la sessió en tots els dispositius.
            </p>
            <form
              noValidate
              onSubmit={async (e) => {
                e.preventDefault();
                setError("");
                const f = new FormData(e.currentTarget);
                if (f.get("new_password") !== f.get("confirm")) {
                  setError("Les contrasenyes noves no coincideixen.");
                  return;
                }
                setBusy(true);
                try {
                  await api("/password", {
                    method: "PUT",
                    body: JSON.stringify({
                      current_password: f.get("current_password"),
                      new_password: f.get("new_password"),
                    }),
                  });
                  await refresh();
                } catch (e: any) {
                  setError(e.message);
                } finally {
                  setBusy(false);
                }
              }}
            >
              <label>
                Contrasenya actual
                <input
                  type="password"
                  name="current_password"
                  autoComplete="current-password"
                />
              </label>
              <label>
                Contrasenya nova
                <input
                  type="password"
                  name="new_password"
                  autoComplete="new-password"
                  minLength={12}
                />
                <span className="muted small">Com a mínim 12 caràcters.</span>
              </label>
              <label>
                Repeteix la contrasenya nova
                <input
                  type="password"
                  name="confirm"
                  autoComplete="new-password"
                />
              </label>
              <button className="secondary" disabled={busy}>
                Canvia la contrasenya
              </button>
            </form>
          </section>
        )}
      </div>
      {!initial && <ProfileWeightHistory refresh={refresh} />}
    </>
  );
}
export function Statistics({ refresh, referenceDate = today() }: { refresh: () => void; referenceDate?: string }) {
  const { athleteId } = useSport();
  const [start, setStart] = useState(() => {
      const d = new Date(referenceDate + "T12:00:00");
      d.setDate(d.getDate() - 89);
      return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    }),
    [end, setEnd] = useState(referenceDate),
    [group, setGroup] = useState("weekly"),
    [first, setFirst] = useState(""),
    [second, setSecond] = useState(""),
    [version, setVersion] = useState(0);
  const { data: report, error } = useLoad<any>(
    "/statistics?" +
      new URLSearchParams({
        ...(start ? { start } : {}),
        ...(end ? { end } : {}),
      }),
    version,
  );
  const s = report?.treadmill;
  const rows = report?.sport_evolution || [];
  const { data: entries } = useLoad<Entry[]>("/workouts", version);
  const a = entries?.find((e) => e.document.id === first),
    b = entries?.find((e) => e.document.id === second);
  const { data: comparison } = useLoad<any>(
    first && second
      ? "/compare?" + new URLSearchParams({ first, second })
      : "/metrics",
  );
  if (!s && error)
    return (
      <>
        <Heading title="Estadístiques" />
        <ErrorBox text={error} />
        <PeriodFilters
          start={start}
          end={end}
          setStart={setStart}
          setEnd={setEnd}
        />
      </>
    );
  const e = s?.evolution || [],
    volume = s?.[group] || [],
    four = s?.four_weeks;
  const point = (i: number) => go(workoutPath(e[i].id, athleteId));
  return (
    <>
      <Heading
        eyebrow="Dades que expliquen el recorregut"
        title="Estadístiques"
        description="Evolució de la cinta. Consulta el pes i la força al final de la pàgina."
      />
      <section className="panel history-controls">
        <PeriodFilters
          start={start}
          end={end}
          setStart={setStart}
          setEnd={setEnd}
        />
        {s && (
          <p className="small muted">
            Període: {dateFmt(s.start)} – {dateFmt(s.end)}. Dies segons la data
            local de cada sessió.
          </p>
        )}
      </section>
      {!s ? (
        <Loading />
      ) : (
        <>
          <div className="dashboard-stats">
            <Stat
              label="Sessions de cinta"
              value={fmt(s.volume.sessions, 0)}
              note="Sessions de cinta del període"
            />
            <Stat
              label="Durada total"
              value={formatDuration(s.volume.duration_s)}
              note={`${s.volume.duration_s_coverage} de ${s.volume.sessions} sessions amb durada`}
            />
            <Stat
              label="Distància total"
              value={fmt(
                s.volume.distance_m == null ? null : s.volume.distance_m / 1000,
                2,
              )}
              unit="km"
              note={`${s.volume.distance_m_coverage} de ${s.volume.sessions} sessions amb distància`}
            />
          </div>
          <div className="section-heading">
            <h2>Volum de cinta</h2>
            <div className="segmented">
              <button
                className={group === "weekly" ? "active" : ""}
                onClick={() => setGroup("weekly")}
              >
                Setmanal
              </button>
              <button
                className={group === "monthly" ? "active" : ""}
                onClick={() => setGroup("monthly")}
              >
                Mensual
              </button>
            </div>
          </div>
          <div className="two-col">
            <Plot
              title="Temps acumulat"
              labels={volume.map((v: any) =>
                group === "weekly"
                  ? shortDate(v.period)
                  : new Intl.DateTimeFormat("ca-ES", {
                      month: "short",
                      year: "numeric",
                    }).format(new Date(v.period + "-01T12:00:00")),
              )}
              series={[
                {
                  label: "Durada",
                  data: volume.map((v: any) =>
                    v.sessions === 0
                      ? 0
                      : v.duration_s == null
                        ? null
                        : v.duration_s / 60,
                  ),
                },
              ]}
              unit="min"
              bar
              note="S’inclouen els períodes sense sessions. Els períodes inicial i final poden ser parcials."
            />
            <Plot
              title="Distància acumulada"
              labels={volume.map((v: any) =>
                group === "weekly"
                  ? shortDate(v.period)
                  : new Intl.DateTimeFormat("ca-ES", {
                      month: "short",
                      year: "numeric",
                    }).format(new Date(v.period + "-01T12:00:00")),
              )}
              series={[
                {
                  label: "Distància",
                  data: volume.map((v: any) =>
                    v.sessions === 0
                      ? 0
                      : v.distance_m == null
                        ? null
                        : v.distance_m / 1000,
                  ),
                  color: "#13a38b",
                },
              ]}
              unit="km"
              bar
              note="Sumes de les mètriques disponibles."
            />
          </div>
          <section className="panel detail-panel">
            <h2>Últimes quatre setmanes completes</h2>
            <p className="muted">
              {dateFmt(four.recent_start)} – {dateFmt(four.recent_end)},
              comparades amb {dateFmt(four.prior_start)} –{" "}
              {dateFmt(four.prior_end)}. Aquesta comparació és independent del
              filtre.
            </p>
            <div className="three-col">
              {[
                ["sessions", "Sessions", 1, ""],
                ["duration_s", "Durada", 60, "min"],
                ["distance_m", "Distància", 1000, "km"],
              ].map(([k, label, divisor, unit]) => {
                const diff = four.differences[k];
                return (
                  <div className="trend" key={k}>
                    <h3>{label}</h3>
                    <strong>
                      {k === "duration_s"
                        ? formatDuration(diff.absolute)
                        : `${fmt(diff.absolute == null ? null : diff.absolute / Number(divisor))} ${unit}`}
                    </strong>
                    <p className="muted">
                      {diff.percent == null
                        ? "Sense percentatge de referència"
                        : `${fmt(diff.percent)} % respecte del període anterior`}
                    </p>
                    {k !== "sessions" && (
                      <small className="muted">
                        Cobertura: {four.recent[k + "_coverage"]} de{" "}
                        {four.recent.sessions} sessions recents;{" "}
                        {four.prior[k + "_coverage"]} de {four.prior.sessions}{" "}
                        anteriors.
                      </small>
                    )}
                  </div>
                );
              })}
            </div>
          </section>
          <SportTrends rows={rows} part="running"/>
          <h2>Caminar, córrer i continuïtat</h2>
          <SportTrends rows={rows} part="movement"/>
          {e.some((v:any)=>v.walk_s!=null || v.run_s!=null || v.longest_run_s!=null) && <>
          <div className="two-col">
            <Plot
              title="Minuts confirmats per activitat"
              labels={e.map((d: any) => shortDate(d.date))}
              series={[
                {
                  label: "Caminant",
                  data: e.map((d: any) =>
                    d.walk_s == null ? null : d.walk_s / 60,
                  ),
                  color: "#3975d5",
                },
                {
                  label: "Corrent",
                  data: e.map((d: any) =>
                    d.run_s == null ? null : d.run_s / 60,
                  ),
                },
              ]}
              unit="min"
              onPoint={point}
              note={`${e.filter((d: any) => d.complete).length} de ${e.length} sessions amb cobertura completa. La resta són parcials; no es dedueixen trams de la FC.`}
            />
            <Plot
              title="Tram continu confirmat més llarg"
              labels={e.map((d: any) => shortDate(d.date))}
              series={[
                {
                  label: "Trot continu",
                  data: e.map((d: any) =>
                    d.longest_run_s == null ? null : d.longest_run_s / 60,
                  ),
                },
              ]}
              unit="min"
              onPoint={point}
              note="Una pausa o un buit desconegut interromp la continuïtat. El zero requereix evidència."
            />
          </div>
          </>}
          <section className="panel detail-panel">
            <h2>Resposta cardíaca a càrregues comparables</h2>
            <p className="muted">
              Mateixa activitat i modalitat, velocitat ±0,3 km/h, pendent ±0,5
              punts i durada ±10 % (mínim 15 s), respecte del primer bloc del
              grup. La FC del grup es pondera per durada.
            </p>
            {s.heart_groups.length ? (
              s.heart_groups
                .map((g: any, i: number) => (
                  <div className="heart-group" key={i}>
                    <h3>
                      {labels[g.modality]} · {labels[g.activity]} ·{" "}
                      {fmt(g.speed_kmh)} km/h ·{" "}
                      {fmt(g.incline_pct)} % · {formatDuration(g.duration_s)}
                    </h3>
                    <p>
                      {g.count} blocs · FC mitjana ponderada:{" "}
                      {fmt(g.hr_avg_bpm)} bpm
                    </p>
                    <div className="table-scroll">
                      <table>
                        <thead>
                          <tr>
                            <th>Sessió</th>
                            <th>Durada</th>
                            <th>Velocitat (km/h)</th>
                            <th>Pendent (%)</th>
                            <th>FC mitjana (bpm)</th>
                          </tr>
                        </thead>
                        <tbody>
                          {g.blocks.map((b: any, j: number) => (
                            <tr key={j}>
                              <td>
                                <a href={"#" + workoutPath(b.session_id, athleteId)}>
                                  {dateFmt(b.date)}
                                </a>
                              </td>
                              <td>{formatDuration(b.duration_s)}</td>
                              <td>{fmt(b.speed_kmh)}</td>
                              <td>{fmt(b.incline_pct)}</td>
                              <td>{fmt(b.hr_avg_bpm)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                ))
            ) : (
              <p className="notice">
                No hi ha prou blocs comparables entre sessions. Es mostren les
                dades descriptives disponibles.
              </p>
            )}
          </section>
          <SportTrends rows={rows} part="power"/>
          <section className="panel detail-panel">
            <h2>Compara dues sessions</h2>
            <div className="two-col">
              {[
                [first, setFirst, "Primera sessió"],
                [second, setSecond, "Segona sessió"],
              ].map(([value, setter, label]: any) => (
                <label key={label}>
                  {label}
                  <select
                    value={value}
                    onChange={(ev) => {
                      setter(ev.target.value);
                      if (setter===setFirst) setSecond("");
                    }}
                  >
                    <option value="">Selecciona una sessió</option>
                    {entries?.filter(x=>setter===setFirst || !a || (a.document.modality===x.document.modality && x.document.id!==first)).map((x) => (
                      <option key={x.document.id} value={x.document.id}>
                        {labels[x.document.modality || "treadmill"]} · {dateFmt(x.document.local_date)} ·{" "}
                        {x.document.plan?.objective || "Objectiu no registrat"}{" "}
                        · {x.document.id.slice(-6)}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
            </div>
            {a && b ? (
              <>
                <div className="actions">
                  <a href={"#" + workoutPath(first, athleteId)}>Obre la primera sessió</a>
                  <a href={"#" + workoutPath(second, athleteId)}>Obre la segona sessió</a>
                </div>
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Mètrica</th>
                        <th>Primera sessió</th>
                        <th>Segona sessió</th>
                        <th>Diferència (segona − primera)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries(metrics).map(([k, [label]]) => (
                        <tr key={k}>
                          <th>{label}</th>
                          <td>{formatMetricValue(k, comparison?.[k]?.first, true)}
                            {comparison?.[k]?.first_reading?.kind === "calculated" && " · Càlcul"}</td>
                          <td>{formatMetricValue(k, comparison?.[k]?.second, true)}
                            {comparison?.[k]?.second_reading?.kind === "calculated" && " · Càlcul"}</td>
                          <td>
                            {formatMetricValue(k, comparison?.[k]?.difference, true)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="muted small">
                  Diferències descriptives; no indiquen per si soles una millora
                  o una desviació del pla.
                </p>
              </>
            ) : (
              <p className="muted">
                Tria dues sessions per veure les diferències.
              </p>
            )}
          </section>
          <WeightHistory
            weights={report.weights}
            weightChange={report.weight_change_kg}
            filtered
            onChange={() => {
              setVersion((v) => v + 1);
              refresh();
            }}
          />
          <SportTrends rows={rows} part="strength"/>
        </>
      )}
    </>
  );
}

type SportPoint = { id:string; date:string; modality:string; manual_distance?:boolean; metrics:Record<string,number> };
function SportTrends({rows,part}: {rows:SportPoint[]; part:"running"|"movement"|"power"|"strength"}) {
  const {athleteId} = useSport();
  const running = rows.filter(r=>r.modality==="treadmill");
  const strength = rows.filter(r=>r.modality==="strength");
  const dark = document.documentElement.dataset.theme==="dark";
  const colors = dark ? ["#a18deb","#55c98a","#ef7897","#60a5fa","#f5aa50","#42c9be","#bc91ed","#d4bc6a","#8da7f4"]
    : ["#5653d8","#18764a","#c03260","#2069bf","#ba560e","#008477","#8744b7","#896700","#4a60bc"];
  function plot(title:string, unit:string, fields:[string,string,number][], divisor=1, items=running, note?:string) {
    if(!items.some(row=>fields.some(([key])=>row.metrics[key]!=null))) return null;
    return <Plot title={title} unit={unit} note={note}
      labels={items.map(row=>shortDate(row.date))}
      series={fields.map(([key,label,color])=>({label,color:colors[color],
        data:items.map(row=>row.metrics[key]==null?null:row.metrics[key]/divisor)}))}
      onPoint={i=>go(workoutPath(items[i].id,athleteId))}/>;
  }
  const heart = (items:SportPoint[])=>plot("Freqüència cardíaca","bpm",[["hr_avg_bpm","FC mitjana",2],["hr_max_bpm","FC màxima",6]],1,items);
  const known = strength.filter(r=>r.metrics.duration_s!=null);
  return <section className="sport-trends">
    {part==="running" && <>
    <h2 className="tone-distance"><Footprints/> Cinta · {running.length} {running.length===1?"sessió":"sessions"}</h2>
    {!running.length ? <p className="muted">No hi ha sessions de cinta en aquest període.</p> : <>
      <div className="two-col">
        {plot("Durada per sessió","min",[["duration_s","Durada",0]],60)}
        {plot("Distància per sessió","km",[["distance_m","Distància",1]],1000,running,
          running.some(r=>r.manual_distance)?"Inclou totals de cinta corregits al rellotge.":undefined)}
        {plot("Velocitat","km/h",[["speed_avg_kmh","Mitjana",3],["speed_max_kmh","Màxima",8]])}
        {plot("Ritme mitjà","min/km",[["pace_avg_s_km","Ritme",3]],60)}
      </div>
      <h2 className="tone-red">Freqüència cardíaca i zones</h2>
      <div className="two-col">
        {heart(running)}
        {plot("Temps per zona cardíaca","min",Array.from({length:5},(_,i)=>["zone_"+(i+1)+"_s","Z"+(i+1),[3,5,7,4,2][i]]),60)}
      </div>
    </>}
    </>}
    {part==="movement" && <div className="two-col">
        {plot("Temps classificat pel rellotge","min",[["walk_s","Caminant",5],["run_s","Corrent",0]],60)}
        {plot("Distància classificada pel rellotge","km",[["walk_m","Caminant",5],["run_m","Corrent",0]],1000)}
      </div>}
      {part==="power" && running.some(r=>["power_avg_w","power_max_w","cadence_spm","stride_m","ground_contact_ms","vertical_oscillation_cm","vertical_ratio_pct"].some(k=>r.metrics[k]!=null)) && <>
        <h2 className="tone-orange"><Zap/>Potència i dinàmica de cursa</h2>
        <div className="two-col">
          {plot("Potència","W",[["power_avg_w","Mitjana",4],["power_max_w","Màxima",7]])}
          {plot("Cadència","passos/min",[["cadence_spm","Cadència",5]])}
          {plot("Longitud del pas","m",[["stride_m","Longitud",6]])}
          {plot("Contacte amb el terra","ms",[["ground_contact_ms","Contacte",7]])}
          {plot("Oscil·lació vertical","cm",[["vertical_oscillation_cm","Oscil·lació",8]])}
          {plot("Ràtio vertical","%",[["vertical_ratio_pct","Ràtio",0]])}
        </div></>}
    {part==="strength" && strength.length>0 && <>
      <h2 className="tone-orange"><Dumbbell/> Força · {strength.length} {strength.length===1?"sessió":"sessions"}</h2>
      <p className="muted">Durada acumulada · {known.length?formatDuration(known.reduce((sum,r)=>sum+r.metrics.duration_s,0)):"No registrada"}</p>
      <div className="two-col">{plot("Durada de força","min",[["duration_s","Durada",0]],60,strength)}{heart(strength)}</div>
    </>}
  </section>;
}
