import { useState } from "react";
import {
  api,
  fmt,
  dateFmt,
  shortDate,
  go,
  labels,
  metrics,
  formatMetric,
  today,
  type Entry,
} from "./data";
import { Heading, ErrorBox, Loading, Stat, Plot, useLoad, Empty } from "./ui";
import { PeriodFilters, WeightForm } from "./sessions";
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
      <ErrorBox text={error} />
      {message && (
        <p role="status" className="notice success">
          {message}
        </p>
      )}
      <div className="two-col align-start">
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
    </>
  );
}
export function Statistics() {
  const [start, setStart] = useState(() => {
      const d = new Date();
      d.setDate(d.getDate() - 89);
      return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    }),
    [end, setEnd] = useState(today()),
    [group, setGroup] = useState("weekly"),
    [first, setFirst] = useState(""),
    [second, setSecond] = useState(""),
    [version, setVersion] = useState(0),
    [weigh, setWeigh] = useState(false),
    [weightError, setWeightError] = useState(""),
    [editingWeight, setEditingWeight] = useState<any>(null),
    [deleteWeight, setDeleteWeight] = useState<string | null>(null);
  const { data: s, error } = useLoad<any>(
    "/statistics?" +
      new URLSearchParams({
        ...(start ? { start } : {}),
        ...(end ? { end } : {}),
      }),
    version,
  );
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
    w = s?.weights || [],
    four = s?.four_weeks;
  const point = (i: number) => go("/workouts/" + e[i].id);
  return (
    <>
      <Heading
        eyebrow="Dades que expliquen el recorregut"
        title="Estadístiques"
        description="Volum, continuïtat i evolució. Sense quotes setmanals obligatòries."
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
              label="Sessions"
              value={fmt(s.volume.sessions, 0)}
              note="Totes les sessions del període"
            />
            <Stat
              label="Durada total"
              value={fmt(
                s.volume.duration_s == null ? null : s.volume.duration_s / 60,
              )}
              unit="min"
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
          <div className="two-col">
            <Plot
              title="Durada per sessió"
              labels={e.map((d: any) => shortDate(d.date))}
              series={[
                {
                  label: "Durada",
                  data: e.map((d: any) =>
                    d.duration_s == null ? null : d.duration_s / 60,
                  ),
                },
              ]}
              unit="min"
              onPoint={point}
              note="Un buit indica que la durada no s’ha registrat."
            />
            <Plot
              title="Distància per sessió"
              labels={e.map((d: any) => shortDate(d.date))}
              series={[
                {
                  label: "Distància",
                  data: e.map((d: any) =>
                    d.distance_m == null ? null : d.distance_m / 1000,
                  ),
                  color: "#13a38b",
                },
              ]}
              unit="km"
              onPoint={point}
              note="Cobertura indicada al resum del període."
            />
          </div>
          <div className="section-heading">
            <h2>Volum d’entrenament</h2>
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
              note="Sumes de les mètriques disponibles; consulta’n la cobertura a sota."
            />
          </div>
          <details className="panel detail-panel">
            <summary>Cobertura per període</summary>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Inici del període</th>
                    <th>Sessions</th>
                    <th>Amb durada</th>
                    <th>Amb distància</th>
                  </tr>
                </thead>
                <tbody>
                  {volume.map((v: any) => (
                    <tr key={v.period}>
                      <td>
                        {dateFmt(
                          group === "weekly" ? v.period : v.period + "-01",
                        )}
                      </td>
                      <td>{v.sessions}</td>
                      <td>{v.duration_s_coverage}</td>
                      <td>{v.distance_m_coverage}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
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
                      {fmt(
                        diff.absolute == null
                          ? null
                          : diff.absolute / Number(divisor),
                      )}{" "}
                      {unit}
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
          <h2>Caminar, córrer i continuïtat</h2>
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
                  color: "#13a38b",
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
          <section className="panel detail-panel">
            <h2>Resposta cardíaca a càrregues comparables</h2>
            <p className="muted">
              Mateixa activitat; velocitat ±0,3 km/h, pendent ±0,5 punts i
              durada ±10 % (mínim 15 s), respecte del primer bloc del grup. La
              FC del grup es pondera per durada.
            </p>
            {s.heart_groups.filter(
              (g: any) =>
                g.count > 1 &&
                new Set(g.blocks.map((b: any) => b.session_id)).size > 1,
            ).length ? (
              s.heart_groups
                .filter(
                  (g: any) =>
                    g.count > 1 &&
                    new Set(g.blocks.map((b: any) => b.session_id)).size > 1,
                )
                .map((g: any, i: number) => (
                  <div className="heart-group" key={i}>
                    <h3>
                      {labels[g.activity]} · {fmt(g.speed_kmh)} km/h ·{" "}
                      {fmt(g.incline_pct)} % · {fmt(g.duration_s / 60)} min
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
                            <th>Durada (s)</th>
                            <th>Velocitat (km/h)</th>
                            <th>Pendent (%)</th>
                            <th>FC mitjana (bpm)</th>
                          </tr>
                        </thead>
                        <tbody>
                          {g.blocks.map((b: any, j: number) => (
                            <tr key={j}>
                              <td>
                                <a href={`#/workouts/${b.session_id}`}>
                                  {dateFmt(b.date)}
                                </a>
                              </td>
                              <td>{fmt(b.duration_s)}</td>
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
          <Plot
            title="Freqüència cardíaca registrada"
            labels={s.heart_descriptive.map((d: any) => shortDate(d.date))}
            series={[
              {
                label: "FC mitjana",
                data: s.heart_descriptive.map((d: any) => d.hr_avg_bpm),
              },
              {
                label: "FC màxima",
                data: s.heart_descriptive.map((d: any) => d.hr_max_bpm),
                color: "#df6473",
              },
            ]}
            unit="bpm"
            onPoint={(i) => go("/workouts/" + s.heart_descriptive[i].id)}
            note="Valors descriptius. Les càrregues de sessions diferents poden no ser comparables."
          />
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
                    onChange={(ev) => setter(ev.target.value)}
                  >
                    <option value="">Selecciona una sessió</option>
                    {entries?.map((x) => (
                      <option key={x.document.id} value={x.document.id}>
                        {dateFmt(x.document.local_date)} ·{" "}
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
                  <a href={`#/workouts/${first}`}>Obre la primera sessió</a>
                  <a href={`#/workouts/${second}`}>Obre la segona sessió</a>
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
                      {Object.entries(metrics).map(([k, [label, unit]]) => {
                        const av = a.document.resultado.metrics[k]?.value,
                          bv = b.document.resultado.metrics[k]?.value;
                        return (
                          <tr key={k}>
                            <th>{label}</th>
                            <td>{formatMetric(a.document, k)}</td>
                            <td>{formatMetric(b.document, k)}</td>
                            <td>
                              {comparison?.[k]?.difference != null
                                ? `${fmt(comparison[k].difference)} ${unit}`
                                : "No registrat"}
                            </td>
                          </tr>
                        );
                      })}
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
          <div className="section-heading">
            <h2>Evolució del pes</h2>
            <button className="secondary" onClick={() => setWeigh(true)}>
              Registra el pes
            </button>
          </div>
          <Plot
            title="Pes al llarg del temps"
            labels={w.map((x: any) => shortDate(x.date))}
            series={[
              { label: "Pes", data: w.map((x: any) => x.kg), color: "#13a38b" },
            ]}
            unit="kg"
            note={
              w.length > 1
                ? `${w.length} mesures. Canvi entre la primera i l’última del període: ${fmt(s.weight_change_kg)} kg.`
                : w.length === 1
                  ? "Una sola mesura: encara no es pot calcular l’evolució."
                  : "No hi ha pesatges en aquest període."
            }
          />
          <section className="panel detail-panel">
            <h3>Pesatges del període</h3>
            <ErrorBox text={weightError} />
            {w.map((x: any) => (
              <div className="weight-row" key={x.id}>
                <span>
                  {dateFmt(x.date)} · {fmt(x.kg)} kg
                </span>
                <div className="actions">
                  <button
                    className="text-button"
                    onClick={() => setEditingWeight({ ...x })}
                  >
                    Corregeix
                  </button>
                  <button
                    className="text-button"
                    onClick={() => setDeleteWeight(x.id)}
                  >
                    Suprimeix
                  </button>
                </div>
              </div>
            ))}
          </section>
        </>
      )}
      {weigh && (
        <WeightForm
          close={() => setWeigh(false)}
          done={() => setVersion((v) => v + 1)}
        />
      )}{" "}
      {editingWeight && (
        <div className="modal-backdrop">
          <section
            className="modal panel"
            role="dialog"
            aria-modal="true"
            aria-label="Corregeix el pes"
          >
            <h2>Corregeix el pes</h2>
            <ErrorBox text={weightError} />
            <label>
              Data
              <input
                type="date"
                value={editingWeight.date}
                onChange={(e) =>
                  setEditingWeight({ ...editingWeight, date: e.target.value })
                }
              />
            </label>
            <label>
              Pes (kg)
              <input
                type="number"
                step="0.1"
                value={editingWeight.kg}
                onChange={(e) =>
                  setEditingWeight({
                    ...editingWeight,
                    kg: Number(e.target.value),
                  })
                }
              />
            </label>
            <div className="actions">
              <button
                className="secondary"
                onClick={() => setEditingWeight(null)}
              >
                Cancel·la
              </button>
              <button
                className="primary"
                onClick={async () => {
                  try {
                    await api("/weights", {
                      method: "POST",
                      body: JSON.stringify(editingWeight),
                    });
                    setEditingWeight(null);
                    setVersion((v) => v + 1);
                  } catch (e: any) {
                    setWeightError(e.message);
                  }
                }}
              >
                Desa el pes
              </button>
            </div>
          </section>
        </div>
      )}
      {deleteWeight && (
        <div className="modal-backdrop">
          <section
            className="modal panel"
            role="alertdialog"
            aria-modal="true"
            aria-label="Confirma la supressió del pesatge"
          >
            <h2>Vols suprimir aquest pesatge?</h2>
            <p>Aquesta acció no es pot desfer.</p>
            <div className="actions">
              <button
                className="secondary"
                onClick={() => setDeleteWeight(null)}
              >
                Cancel·la
              </button>
              <button
                className="danger-button"
                onClick={async () => {
                  try {
                    await api("/weights/" + deleteWeight, { method: "DELETE" });
                    setVersion((v) => v + 1);
                  } catch (e: any) {
                    setWeightError(e.message);
                  }
                  setDeleteWeight(null);
                }}
              >
                Suprimeix el pesatge
              </button>
            </div>
          </section>
        </div>
      )}
    </>
  );
}
