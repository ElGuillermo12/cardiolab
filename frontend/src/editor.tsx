import { useEffect, useState } from "react";
import { Upload, ChevronLeft, Plus, X, Check, FileText } from "lucide-react";
import {
  api,
  emptyDoc,
  fmt,
  dateFmt,
  formatMetric,
  formatTarget,
  go,
  labels,
  metrics,
  type Doc,
  type Entry,
  type Attachment,
  type Target,
} from "./data";
import { ErrorBox, Heading, Loading } from "./ui";
import { GarminImportOption } from "./garmin";
function StructuredField({
  label,
  value,
  onChange,
  error,
}: {
  label: string;
  value: any;
  onChange: (value: any) => void;
  error: (v: string) => void;
}) {
  const [text, setText] = useState(JSON.stringify(value, null, 2));
  return (
    <label>
      {label}
      <textarea
        className="code-input"
        rows={8}
        value={text}
        onChange={(e) => {
          setText(e.target.value);
          try {
            onChange(JSON.parse(e.target.value));
            error("");
          } catch {
            error(`Revisa «${label}»: el JSON no és vàlid.`);
          }
        }}
      />
    </label>
  );
}
export function Editor({ identifier }: { identifier?: string }) {
  const [doc, setDoc] = useState<Doc>(emptyDoc),
    [loading, setLoading] = useState(!!identifier),
    [mode, setMode] = useState(identifier ? "manual" : "upload"),
    [raw, setRaw] = useState(""),
    [files, setFiles] = useState<File[]>([]),
    [existing, setExisting] = useState<Attachment[]>([]),
    [openedRevision, setOpenedRevision] = useState<number | null>(null),
    [removed, setRemoved] = useState<string[]>([]),
    [error, setError] = useState(""),
    [structureErrors, setStructureErrors] = useState<Record<string, string>>(
      {},
    ),
    [preview, setPreview] = useState<any>(null),
    [busy, setBusy] = useState(false),
    [requestId, setRequestId] = useState(crypto.randomUUID());
  useEffect(() => {
    if (identifier)
      api("/workouts/" + identifier)
        .then((e: Entry) => {
          if (e.garmin_import || e.fit_import) return go("/workouts/" + identifier);
          setDoc(e.document);
          setExisting(e.attachments);
          setOpenedRevision(e.revision);
        })
        .catch((e) => setError(e.message))
        .finally(() => setLoading(false));
  }, [identifier]);
  const change = (fn: (d: Doc) => void) =>
    setDoc((old) => {
      const next = structuredClone(old);
      fn(next);
      return next;
    });
  const ensurePlan = (d: Doc) =>
    d.plan ||
    (d.plan = {
      objective: null,
      description: null,
      instructions: null,
      targets: {},
      segments: [],
    });
  function payload() {
    const body = new FormData();
    body.set("document", mode === "upload" ? raw : JSON.stringify(doc));
    body.set("imported", String(mode === "upload"));
    body.set("removed", JSON.stringify(removed));
    files.forEach((f) => body.append("files", f));
    return body;
  }
  const editingRevision = mode === "manual" ? openedRevision : null;
  async function review(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    if (Object.values(structureErrors).some(Boolean) && mode === "manual") {
      setError("Revisa els camps de dades estructurades abans de continuar.");
      return;
    }
    setBusy(true);
    try {
      const body = payload();
      if (editingRevision !== null) {
        body.set("expected_revision", String(editingRevision));
      }
      const p = await api("/workouts/preview", {
        method: "POST",
        body,
      });
      setPreview(p);
      setRequestId(crypto.randomUUID());
      window.scrollTo(0, 0);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  async function save() {
    setBusy(true);
    setError("");
    try {
      const body = payload();
      body.set("request_id", requestId);
      body.set("expected_revision", String(editingRevision ?? preview.revision));
      const e = await api("/workouts", { method: "POST", body });
      go("/workouts/" + e.document.id);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  if (loading) return <Loading />;
  if (identifier && openedRevision === null) {
    return <ErrorBox text={error} />;
  }
  if (preview) {
    const d: Doc = preview.document;
    return (
      <>
        <Heading
          eyebrow="Revisa abans de desar"
          title={
            preview.revision ? "Confirma la correcció" : "Confirma la sessió"
          }
          description="El pla, els resultats i els fitxers es desaran en una sola operació."
        />
        <ErrorBox text={error} />
        {preview.warnings.map((w: string, i: number) => (
          <p className="notice" key={i}>
            {w}
          </p>
        ))}
        <section className="panel detail-panel">
          <h2>{dateFmt(d.local_date)}</h2>
          <p className="badge">{labels[d.status]}</p>
          <h3>{d.plan?.objective || "Objectiu no registrat"}</h3>
          <p className="prewrap">{d.plan?.description || "No registrat"}</p>
          <p className="prewrap">{d.plan?.instructions || "No registrat"}</p>
          <dl className="results-grid">
            {["duration_s", "distance_m", "hr_avg_bpm", "hr_max_bpm"].map(
              (k) => (
                <div key={k}>
                  <dt>{metrics[k][0]}</dt>
                  <dd>{formatMetric(d, k)}</dd>
                </div>
              ),
            )}
          </dl>
          <h3>Objectius previstos</h3>
          {Object.entries(d.plan?.targets || {})
            .filter(([, t]) => t)
            .map(([k, t]) => (
              <p key={k}>
                {metrics[k][0]}: {formatTarget(k, t!)}
              </p>
            ))}
          <p>
            {d.plan?.segments.length || 0} trams previstos ·{" "}
            {d.resultado.segments.length} trams realitzats
          </p>
          <h3>Valoració</h3>
          <p>{d.resultado.assessment?.text || "No registrat"}</p>
          <h3>Fitxers</h3>
          {preview.attachments.length ? (
            <ul>
              {preview.attachments.map((a: Attachment, i: number) => (
                <li key={i}>
                  {a.filename} · {fmt(a.size / 1024)} KiB
                </li>
              ))}
            </ul>
          ) : (
            <p>No registrat</p>
          )}
          {preview.removed.length > 0 && (
            <p className="unfavorable">
              Se suprimiran: {preview.removed.join(", ")}
            </p>
          )}
        </section>
        {preview.revision > 0 && (
          <section className="panel detail-panel">
            <h2>Canvis respecte de la sessió desada</h2>
            {preview.changes.length ? (
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Camp del contracte</th>
                      <th>Abans</th>
                      <th>Després</th>
                    </tr>
                  </thead>
                  <tbody>
                    {preview.changes.map((c: any) => (
                      <tr key={c.field}>
                        <td>
                          {metrics[c.field.split(".").slice(-2)[0]]?.[0] ||
                            c.field}
                        </td>
                        <td>
                          <pre>
                            {c.before == null
                              ? "No registrat"
                              : JSON.stringify(c.before, null, 2)}
                          </pre>
                        </td>
                        <td>
                          <pre>
                            {c.after == null
                              ? "No registrat"
                              : JSON.stringify(c.after, null, 2)}
                          </pre>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p>Les dades de la sessió no han canviat.</p>
            )}
          </section>
        )}
        <details className="panel detail-panel">
          <summary>Consulta totes les dades validades</summary>
          <pre className="json-preview">{JSON.stringify(d, null, 2)}</pre>
        </details>
        <div className="form-footer">
          <button
            className="secondary"
            disabled={busy}
            onClick={() => setPreview(null)}
          >
            Torna a editar
          </button>
          <button className="primary" disabled={busy} onClick={save}>
            <Check size={18} />
            {busy ? "Desant…" : "Confirma i desa"}
          </button>
        </div>
      </>
    );
  }
  return (
    <>
      <a
        href={identifier ? `#/workouts/${identifier}` : "#/"}
        className="back-link"
      >
        <ChevronLeft size={16} />
        Torna
      </a>
      <Heading
        eyebrow={
          identifier
            ? "Correcció de dades"
            : "Una nova entrada al teu historial"
        }
        title={identifier ? "Edita la sessió" : "Registra una sessió"}
        description="Pots començar amb un resum. Afegeix només les dades que coneixes."
      />
      <ErrorBox text={error} />
      <div className="segmented registration-mode">
        {!identifier && <GarminImportOption />}
        <button
          type="button"
          aria-pressed={mode === "upload"}
          className={mode === "upload" ? "active" : ""}
          onClick={() => setMode("upload")}
        >
          <Upload size={18} />
          Puja fitxers
        </button>
        <button
          type="button"
          aria-pressed={mode === "manual"}
          className={mode === "manual" ? "active" : ""}
          onClick={() => setMode("manual")}
        >
          <PencilIcon />
          Introdueix les dades manualment
        </button>
      </div>
      <form onSubmit={review} noValidate>
        {mode === "upload" ? (
          <section className="panel detail-panel">
            {!identifier && <><h2>Fitxer FIT</h2>
              <p>Selecciona un FIT d’una sessió per importar-la directament. Màxim 8 MiB.</p>
              <label className="upload-zone">Importa un fitxer FIT
                <input type="file" accept=".fit" disabled={busy} onChange={async event=>{
                  const file=event.target.files?.[0];
                  event.target.value="";
                  if(!file || !window.confirm("Vols importar aquesta sessió FIT?")) return;
                  const body=new FormData();
                  body.set("file",file);
                  setBusy(true);
                  try { const result=await api("/import-fit",{method:"POST",body});go("/workouts/"+result.id); }
                  catch(e){setError((e as Error).message);}
                  finally {setBusy(false);}
                }}/>
              </label></>}
            <h2>JSON de CardioLab</h2>
            <p className="muted">
              Puja una sessió individual amb el pla i el resultat. El JSON
              original es conservarà amb els adjunts. Les captures i els CSV no
              s’analitzen automàticament.
            </p>
            <label className="upload-zone">
              <Upload size={28} />
              <strong>Selecciona el JSON de la sessió</strong>
              <span>Contracte de CardioLab v1 · Màxim 4 MiB</span>
              <input
                className="sr-only"
                type="file"
                accept=".json,application/json"
                onChange={async (e) => {
                  const f = e.target.files?.[0];
                  if (f) {
                    if (f.size > 4 * 1024 * 1024) {
                      setError("El JSON supera el límit de 4 MiB.");
                      return;
                    }
                    setRaw(await f.text());
                    setError("");
                  }
                }}
              />
            </label>
            {raw && (
              <p className="notice success">
                <FileText size={18} />
                JSON carregat. Previsualitza’l per validar-ne el contingut.
              </p>
            )}
            <details>
              <summary>Enganxa o revisa el JSON</summary>
              <label>
                Contingut del JSON
                <textarea
                  className="code-input"
                  rows={14}
                  value={raw}
                  onChange={(e) => setRaw(e.target.value)}
                  placeholder="Enganxa aquí el JSON de la sessió"
                />
              </label>
            </details>
          </section>
        ) : (
          <>
            <section className="panel detail-panel">
              <h2>Dades de la sessió</h2>
              <div className="form-grid">
                <label>
                  Data de l’entrenament
                  <input
                    type="date"
                    value={doc.local_date}
                    onChange={(e) =>
                      change((d) => {
                        d.local_date = e.target.value;
                      })
                    }
                  />
                </label>
                <label>
                  Hora (opcional)
                  <input
                    type="time"
                    value={doc.local_time || ""}
                    onChange={(e) =>
                      change((d) => {
                        d.local_time = e.target.value || null;
                      })
                    }
                  />
                </label>
                <label>
                  Estat
                  <select
                    value={doc.status}
                    onChange={(e) =>
                      change((d) => {
                        d.status = e.target.value;
                      })
                    }
                  >
                    {["completed", "partial", "interrupted"].map((k) => (
                      <option key={k} value={k}>
                        {labels[k]}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Procedència de la data
                  <input
                    value={doc.date_source || ""}
                    onChange={(e) =>
                      change((d) => {
                        d.date_source = e.target.value || null;
                      })
                    }
                    placeholder="Per exemple: registre de la cinta"
                  />
                </label>
              </div>
              <label>Modalitat<select value={doc.modality} onChange={e=>change(d=>{d.modality=e.target.value})}>
                <option value="treadmill">Cinta</option><option value="strength">Força</option>
                <option value="outdoor">Exterior</option>
              </select></label>
              <details>
                <summary>Instant i identificadors d’origen (opcional)</summary>
                <p className="muted small">
                  Conserva l’instant només si es coneix. En corregir la data o
                  l’hora, corregeix també l’instant o deixa’l buit si era
                  erroni.
                </p>
                <div className="form-grid">
                  <label>
                    Instant amb zona UTC
                    <input
                      value={doc.occurred_at || ""}
                      placeholder="2026-11-24T17:00:00Z"
                      onChange={(e) =>
                        change((d) => {
                          d.occurred_at = e.target.value || null;
                        })
                      }
                    />
                  </label>
                  <label>
                    Zona horària
                    <input
                      value={doc.timezone || ""}
                      placeholder="Europe/Madrid"
                      onChange={(e) =>
                        change((d) => {
                          d.timezone = e.target.value || null;
                        })
                      }
                    />
                  </label>
                  <label>
                    Identificador de Garmin
                    <input
                      value={doc.garmin_id || ""}
                      onChange={(e) =>
                        change((d) => {
                          d.garmin_id = e.target.value || null;
                        })
                      }
                    />
                  </label>
                </div>
              </details>
            </section>
            <section className="panel detail-panel">
              <h2>Pla original</h2>
              <p className="muted">
                Deixa els camps buits si no es coneix el pla. No es reconstruirà
                a partir del resultat.
              </p>
              {[
                ["objective", "Objectiu"],
                ["description", "Descripció"],
                ["instructions", "Indicacions previstes"],
              ].map(([k, l]) => (
                <label key={k}>
                  {l}
                  <textarea
                    rows={k === "objective" ? 2 : 3}
                    value={(doc.plan as any)?.[k] || ""}
                    onChange={(e) =>
                      change((d) => {
                        (ensurePlan(d) as any)[k] = e.target.value || null;
                      })
                    }
                  />
                </label>
              ))}
            </section>
            <section className="panel detail-panel">
              <h2>Resultats i objectius</h2>
              <p className="muted">
                Els camps buits són desconeguts; el zero és un valor registrat.
                Durades en segons i distàncies en metres.
              </p>
              <div className="metric-editor">
                {Object.entries(metrics).map(
                  ([key, [label, unit, min, max]]) => {
                    const m = doc.resultado.metrics[key],
                      t = doc.plan?.targets[key];
                    return (
                      <div className="metric-edit-row" key={key}>
                        <div className="form-grid">
                          <label>
                            {label}
                            {unit && ` (${unit})`}
                            <input
                              type="number"
                              step="any"
                              min={min}
                              max={max}
                              value={m?.value ?? ""}
                              onChange={(e) =>
                                change((d) => {
                                  d.resultado.metrics[key] =
                                    e.target.value === ""
                                      ? null
                                      : {
                                          value: Number(e.target.value),
                                          source: m?.source || "user",
                                          kind:
                                            m?.kind ||
                                            (key.includes("effect") ||
                                            key === "calories_kcal" ||
                                            key === "recovery_s"
                                              ? "estimated"
                                              : "observed"),
                                          file: m?.file,
                                          alternatives: m?.alternatives,
                                        };
                                })
                              }
                            />
                          </label>
                          <label>
                            Font
                            <select
                              value={m?.source || "user"}
                              disabled={!m}
                              onChange={(e) =>
                                change((d) => {
                                  d.resultado.metrics[key]!.source =
                                    e.target.value;
                                })
                              }
                            >
                              {[
                                "user",
                                "treadmill",
                                "garmin",
                                "fit",
                                "calculated",
                                "unknown",
                              ].map((k) => (
                                <option value={k} key={k}>
                                  {labels[k]}
                                </option>
                              ))}
                            </select>
                          </label>
                          <label>
                            Tipus de dada
                            <select
                              value={m?.kind || "observed"}
                              disabled={!m}
                              onChange={(e) =>
                                change((d) => {
                                  d.resultado.metrics[key]!.kind =
                                    e.target.value;
                                })
                              }
                            >
                              {["observed", "estimated", "calculated"].map(
                                (k) => (
                                  <option key={k} value={k}>
                                    {labels[k]}
                                  </option>
                                ),
                              )}
                            </select>
                          </label>
                        </div>
                        <details open={!!t || undefined}>
                          <summary>
                            Objectiu de {label.toLocaleLowerCase("ca-ES")}
                          </summary>
                          <label className="check-label">
                            <input
                              type="checkbox"
                              checked={!!t}
                              onChange={(e) =>
                                change((d) => {
                                  ensurePlan(d).targets[key] = e.target.checked
                                    ? {
                                        kind: "exact",
                                        value: 0,
                                        min: null,
                                        max: null,
                                        rule: "match",
                                      }
                                    : null;
                                })
                              }
                            />
                            Hi ha un objectiu per a aquesta mètrica
                          </label>
                          {t && (
                            <div className="form-grid">
                              <label>
                                Tipus d’objectiu
                                <select
                                  value={t.kind}
                                  onChange={(e) =>
                                    change((d) => {
                                      ensurePlan(d).targets[key] = {
                                        ...t,
                                        kind: e.target.value as Target["kind"],
                                        value:
                                          e.target.value === "range" ? null : 0,
                                        min:
                                          e.target.value === "range" ? 0 : null,
                                        max:
                                          e.target.value === "range" ? 0 : null,
                                      };
                                    })
                                  }
                                >
                                  {["exact", "range", "min", "max"].map((k) => (
                                    <option value={k} key={k}>
                                      {labels[k]}
                                    </option>
                                  ))}
                                </select>
                              </label>
                              {(t.kind === "range"
                                ? ["min", "max"]
                                : ["value"]
                              ).map((k) => (
                                <label key={k}>
                                  {k === "min"
                                    ? "Límit inferior"
                                    : k === "max"
                                      ? "Límit superior"
                                      : "Valor"}{" "}
                                  ({unit})
                                  <input
                                    type="number"
                                    step="any"
                                    value={(t as any)[k] ?? ""}
                                    onChange={(e) =>
                                      change((d) => {
                                        (ensurePlan(d).targets[key] as any)[k] =
                                          e.target.value === ""
                                            ? null
                                            : Number(e.target.value);
                                      })
                                    }
                                  />
                                </label>
                              ))}
                              <label>
                                Regla de valoració
                                <select
                                  value={t.rule}
                                  onChange={(e) =>
                                    change((d) => {
                                      ensurePlan(d).targets[key]!.rule = e
                                        .target.value as Target["rule"];
                                    })
                                  }
                                >
                                  {[
                                    "match",
                                    "at_least",
                                    "at_most",
                                    "neutral",
                                  ].map((k) => (
                                    <option key={k} value={k}>
                                      {labels[k]}
                                    </option>
                                  ))}
                                </select>
                              </label>
                            </div>
                          )}
                        </details>
                      </div>
                    );
                  },
                )}
              </div>
            </section>
            <section className="panel detail-panel">
              <h2>Observacions i valoració</h2>
              {[
                ["changes", "Canvis respecte del pla"],
                ["observations", "Observacions i incidències"],
              ].map(([k, l]) => (
                <label key={k}>
                  {l}
                  <textarea
                    rows={3}
                    value={(doc.resultado as any)[k] || ""}
                    onChange={(e) =>
                      change((d) => {
                        (d.resultado as any)[k] = e.target.value || null;
                      })
                    }
                  />
                </label>
              ))}
              <label>
                Valoració breu
                <textarea
                  rows={3}
                  value={doc.resultado.assessment?.text || ""}
                  onChange={(e) =>
                    change((d) => {
                      d.resultado.assessment = {
                        text: e.target.value || null,
                        status: d.resultado.assessment?.status || "neutral",
                      };
                    })
                  }
                />
              </label>
              <label>
                Estat de la valoració
                <select
                  value={doc.resultado.assessment?.status || "neutral"}
                  onChange={(e) =>
                    change((d) => {
                      d.resultado.assessment = {
                        text: d.resultado.assessment?.text || null,
                        status: e.target.value,
                      };
                    })
                  }
                >
                  {["neutral", "favorable", "mixed", "unfavorable"].map((k) => (
                    <option key={k} value={k}>
                      {labels[k]}
                    </option>
                  ))}
                </select>
              </label>
            </section>
            <details className="panel detail-panel">
              <summary>
                Trams, mostres i recuperació (dades estructurades)
              </summary>
              <p className="muted">
                Edició segons el contracte JSON v1. Els trams només s’han
                d’indicar quan hi ha evidència. Utilitza [] per buidar una
                llista. Per suprimir una sèrie existent, assigna-li una llista
                buida.
              </p>
              <StructuredField
                label="Trams previstos"
                value={doc.plan?.segments || []}
                onChange={(v) =>
                  change((d) => {
                    ensurePlan(d).segments = v;
                  })
                }
                error={(v) => setStructureErrors((s) => ({ ...s, plan: v }))}
              />
              <StructuredField
                label="Trams realitzats"
                value={doc.resultado.segments}
                onChange={(v) =>
                  change((d) => {
                    d.resultado.segments = v;
                  })
                }
                error={(v) =>
                  setStructureErrors((s) => ({ ...s, segments: v }))
                }
              />
              <StructuredField
                label="Mostres temporals"
                value={doc.resultado.samples}
                onChange={(v) =>
                  change((d) => {
                    d.resultado.samples = v;
                  })
                }
                error={(v) => setStructureErrors((s) => ({ ...s, samples: v }))}
              />
              <StructuredField
                label="Recuperació cardíaca"
                value={doc.resultado.recovery}
                onChange={(v) =>
                  change((d) => {
                    d.resultado.recovery = v;
                  })
                }
                error={(v) =>
                  setStructureErrors((s) => ({ ...s, recovery: v }))
                }
              />
              {Object.values(structureErrors).map((v, i) => (
                <ErrorBox key={i} text={v} />
              ))}
            </details>
          </>
        )}
        <section className="panel detail-panel">
          <h2>Fitxers adjunts</h2>
          <p className="muted">
            Captures PNG, JPEG o WebP i CSV de Garmin. Màxim 10 MiB per fitxer,
            12 fitxers nous i 40 MiB en total.
          </p>
          <label className="button secondary file-picker">
            <Plus size={18} />
            Afegeix fitxers
            <input
              type="file"
              multiple
              accept=".png,.jpg,.jpeg,.webp,.csv"
              className="sr-only"
              onChange={(e) => {
                const selected = Array.from(e.target.files || []);
                setFiles((old) => [...old, ...selected]);
                e.target.value = "";
              }}
            />
          </label>
          <ul className="file-list">
            {existing
              .filter((a) => !removed.includes(a.id!))
              .map((a) => (
                <li key={a.id}>
                  <span>{a.filename}</span>
                  <button
                    type="button"
                    className="icon-button"
                    aria-label={`Suprimeix ${a.filename}`}
                    onClick={() => setRemoved((v) => [...v, a.id!])}
                  >
                    <X size={16} />
                  </button>
                </li>
              ))}
            {files.map((f, i) => (
              <li key={i}>
                <span>
                  {f.name} · {fmt(f.size / 1024)} KiB
                </span>
                <button
                  className="icon-button"
                  type="button"
                  aria-label={`Treu ${f.name}`}
                  onClick={() => setFiles((v) => v.filter((_, j) => i !== j))}
                >
                  <X size={16} />
                </button>
              </li>
            ))}
          </ul>
          {removed.length > 0 && (
            <button
              type="button"
              className="text-button"
              onClick={() => setRemoved([])}
            >
              Desfés la supressió dels adjunts existents
            </button>
          )}
        </section>
        <div className="form-footer">
          <a
            className="button secondary"
            href={identifier ? `#/workouts/${identifier}` : "#/"}
          >
            Cancel·la
          </a>
          <button type="submit" className="primary" disabled={busy}>
            {busy ? "Validant…" : "Previsualitza la sessió"}
          </button>
        </div>
      </form>
    </>
  );
}
function PencilIcon() {
  return <FileText size={18} />;
}
