import { durationParts } from "./workout-metrics";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { AlertCircle, CheckCircle2, Watch } from "lucide-react";
import { api, dateFmt, fmt, go, today } from "./data";
import { ErrorBox, Loading, useLoad } from "./ui";

type Validity = "30" | "90" | "180" | "year";
type GarminStatus = {
  available: boolean;
  configured: boolean;
  created_on?: string | null;
  validity?: Validity | null;
  expires_on?: string | null;
  days_remaining?: number | null;
  last_checked_at?: string | null;
};
const unavailable = "Garmin Connect no està disponible en aquesta instal·lació.";
const validityLabels: Record<Validity, string> = {
  year: "1 any", "30": "30 dies", "90": "90 dies", "180": "180 dies",
};
const checkedDate = new Intl.DateTimeFormat("ca-ES", {
  dateStyle: "long", timeStyle: "short", timeZone: "Europe/Madrid",
});

function scheduleFrom(form: FormData) {
  return form.get("date_mode") === "expiry"
    ? { expires_on: form.get("expires_on") }
    : { created_on: form.get("created_on"), validity: form.get("validity") };
}

function ScheduleFields({ status, disabled }: { status?: GarminStatus; disabled: boolean }) {
  const [mode, setMode] = useState(status?.expires_on && !status.created_on ? "expiry" : "creation");
  return (
    <fieldset disabled={disabled}>
      <label>
        Com vols indicar la caducitat?
        <select name="date_mode" value={mode} onChange={(event) => setMode(event.target.value)}>
          <option value="creation">A partir de la creació i la validesa</option>
          <option value="expiry">Amb la data que mostra Garmin Connect</option>
        </select>
      </label>
      {mode === "expiry" ? (
        <label>
          Data de caducitat
          <input type="date" name="expires_on" required defaultValue={status?.expires_on ?? ""} />
        </label>
      ) : (
        <div className="form-grid">
          <label>
            Data de creació de la clau
            <input type="date" name="created_on" required max={today()} defaultValue={status?.created_on ?? today()} />
          </label>
          <label>
            Validesa
            <select name="validity" defaultValue={status?.validity ?? "year"}>
              <option value="year">1 any</option>
              <option value="30">30 dies</option>
              <option value="90">90 dies</option>
              <option value="180">180 dies</option>
            </select>
          </label>
        </div>
      )}
    </fieldset>
  );
}

export function GarminSettings() {
  const { data: status, error: loadError, setData } = useLoad<GarminStatus>("/garmin");
  const [pending, setPending] = useState<"save" | "test" | "remove" | "dates">();
  const [editingDates, setEditingDates] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const days = status?.days_remaining;
  const expired = days != null && days < 0;
  const expiring = days != null && days >= 0 && days <= 30;
  const openDialog = useCallback((dialog: HTMLDialogElement | null) => {
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const form = event.currentTarget;
    const data = new FormData(form);
    const key = String(data.get("garmin_key") || "").trim();
    setError("");
    setMessage("");
    if (!key) {
      setError("Introdueix la clau API personal de Garmin.");
      return;
    }
    (form.elements.namedItem("garmin_key") as HTMLInputElement).value = "";
    setPending("save");
    try {
      setData(await api("/garmin", {
        method: "POST", body: JSON.stringify({ key, schedule: scheduleFrom(data) }),
      }));
      setMessage("S’ha desat la clau personal de Garmin.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPending(undefined);
    }
  }

  async function saveDates(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    setError("");
    setMessage("");
    setPending("dates");
    try {
      const body = scheduleFrom(new FormData(event.currentTarget));
      setData(await api("/garmin", { method: "PATCH", body: JSON.stringify(body) }));
      setEditingDates(false);
      setMessage("S’ha actualitzat la caducitat de Garmin.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPending(undefined);
    }
  }

  async function testConnection() {
    if (pending) return;
    setError("");
    setMessage("");
    setPending("test");
    try {
      const result = await api("/garmin/test", { method: "POST" });
      setMessage(result.message);
      setData(result);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPending(undefined);
    }
  }

  async function remove() {
    if (pending) return;
    setError("");
    setMessage("");
    setPending("remove");
    try {
      setData(await api("/garmin", { method: "DELETE" }));
      setConfirming(false);
      setEditingDates(false);
      setMessage("S’ha eliminat la clau de Garmin.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPending(undefined);
    }
  }

  return (
    <section className="panel detail-panel garmin-settings" aria-labelledby="garmin-title">
      <header className="garmin-header">
        <div>
          <h2 id="garmin-title">Garmin Connect</h2>
          {status?.configured && <>
            <p className={expired ? "garmin-key-state expired" : "garmin-key-state"}>
              {expired ? <AlertCircle size={18} aria-hidden="true" /> : <CheckCircle2 size={18} aria-hidden="true" />}
              {expired ? "Clau caducada" : "Clau desada"}
            </p>
            <p className="muted small">
              Última comprovació correcta · {status.last_checked_at
                ? checkedDate.format(new Date(status.last_checked_at))
                : "Pendent"}
            </p>
          </>}
        </div>
        {status?.configured && (
          <button type="button" className="secondary" disabled={!!pending || !status.available}
            onClick={testConnection}>
            {pending === "test" ? "Comprovant la connexió…" : "Prova la connexió"}
          </button>
        )}
      </header>
      {!confirming && <ErrorBox text={error || loadError} />}
      {message && <p className="notice success" role="status">{message}</p>}
      {!status && !loadError && <Loading />}
      {status && !status.available && <p className="muted">{unavailable}</p>}
      {status?.configured ? (
        <>
          <div className="garmin-validity">
            {status.validity && <p>Validesa: {validityLabels[status.validity]}</p>}
            {status.expires_on ? (
              <p className={expired ? "notice danger" : expiring ? "notice" : ""}>
                {expired ? "Va caducar el" : "Caduca el"} {dateFmt(status.expires_on)}
                {expiring && (days === 0 ? " · Caduca avui" : days === 1 ? " · Queda 1 dia" : ` · Queden ${days} dies`)}
              </p>
            ) : <p className="muted">Data de caducitat pendent d’indicar.</p>}
            {editingDates ? (
              <form onSubmit={saveDates}>
                <ScheduleFields status={status} disabled={!!pending} />
                <div className="actions">
                  <button type="button" className="secondary" disabled={!!pending}
                    onClick={() => { setEditingDates(false); setError(""); }}>Cancel·la</button>
                  <button type="submit" className="primary" disabled={!!pending}>
                    {pending === "dates" ? "Desant…" : "Desa la caducitat"}
                  </button>
                </div>
              </form>
            ) : (
              <button type="button" className="text-button" disabled={!!pending}
                onClick={() => { setEditingDates(true); setError(""); setMessage(""); }}>
                {status.expires_on ? "Edita la caducitat" : "Indica la caducitat"}
              </button>
            )}
          </div>
          <div className="garmin-remove">
            <button type="button" className="danger-button" disabled={!!pending}
              onClick={() => { setError(""); setMessage(""); setConfirming(true); }}>
              Elimina la clau
            </button>
          </div>
        </>
      ) : status?.available && (
        <form onSubmit={save} autoComplete="off">
          <label>
            Clau API personal de Garmin
            <input name="garmin_key" type="password" autoComplete="off" maxLength={1024} disabled={!!pending} />
          </label>
          <ScheduleFields disabled={!!pending} />
          <button type="submit" className="primary" disabled={!!pending}>
            {pending === "save" ? "Desant la clau…" : "Desa la clau"}
          </button>
        </form>
      )}
      {confirming && (
        <dialog ref={openDialog} className="modal panel native-dialog" aria-labelledby="garmin-remove-title"
          onCancel={(event) => {
            event.preventDefault();
            if (!pending) setConfirming(false);
          }}>
          <h2 id="garmin-remove-title">Vols eliminar la clau de Garmin?</h2>
          <p>Es desconnectarà Garmin de CardioLab. Les sessions registrades es conservaran.</p>
          <ErrorBox text={error} />
          <div className="actions">
            <button type="button" className="secondary" disabled={!!pending}
              onClick={() => setConfirming(false)}>Cancel·la</button>
            <button type="button" className="danger-button" disabled={!!pending} onClick={remove}>
              {pending === "remove" ? "Eliminant la clau…" : "Elimina la clau"}
            </button>
          </div>
        </dialog>
      )}
    </section>
  );
}

const categories = { treadmill: "Cinta", strength: "Força" } as const;
type ActivityCategory = keyof typeof categories;
export type GarminActivity = {
  id: string;
  offset?: number;
  category: ActivityCategory;
  name: string;
  started_local: string | null;
  duration_s: number | null;
  distance_m?: number;
};

const defaultActivityNames = {
  treadmill: { originals: ["Entrenamiento en cinta", "Treadmill Running"], catalan: "Entrenament en cinta" },
  strength: { originals: ["Fuerza", "Strength Training"], catalan: "Força" },
};

export function activityName(activity: GarminActivity) {
  const { originals, catalan } = defaultActivityNames[activity.category];
  return originals.includes(activity.name) ? catalan : activity.name;
}

export function activityDuration(seconds: number | null) {
  if (seconds === null) return "No disponible";
  return durationParts(seconds).map((part) => part.join(" ")).join(" ");
}

export function GarminImportOption({onOpen, onClose, automatic}: {onOpen:()=>void; onClose:()=>void; automatic:boolean}) {
  const { data: status, error } = useLoad<GarminStatus>("/garmin");
  const [open, setOpen] = useState(false);
  const [category, setCategory] = useState<ActivityCategory>("treadmill");
  const [activities, setActivities] = useState<GarminActivity[] | null>(null);
  const [activityError, setActivityError] = useState("");
  const [chosen, setChosen] = useState<GarminActivity>();
  const [manualDistance, setManualDistance] = useState(false);
  const [importError, setImportError] = useState("");
  const [importing, setImporting] = useState(false);
  const request = useRef<AbortController | null>(null);
  const tabs = useRef<Partial<Record<ActivityCategory, HTMLButtonElement>>>({});
  const openDialog = useCallback((dialog: HTMLDialogElement | null) => {
    if (dialog && !dialog.open) dialog.showModal();
  }, []);
  useEffect(() => () => request.current?.abort(), []);

  function close() {
    request.current?.abort();
    setChosen(undefined);
    setOpen(false);
    onClose();
  }

  const [offset,setOffset] = useState<number | null>(null);
  const [limits,setLimits] = useState({treadmill:10,strength:10});
  const [loadingMore,setLoadingMore] = useState(false);

  async function showActivities() {
    setActivities(null);
    setCategory("treadmill");
    setLimits({treadmill:10,strength:10});
    setOffset(null);
    setOpen(true);
    onOpen();
    await loadBlock(0);
  }

  async function loadBlock(start:number) {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setActivityError("");
    setLoadingMore(true);
    try {
      const result = await api("/garmin/activities"+(start?"?offset="+start:""), {signal:controller.signal});
      if (controller.signal.aborted) return;
      setOffset(result.next_offset ?? null);
      setActivities(previous=>{
        const byId = new Map((previous ?? []).map(item=>[item.id,item]));
        for(const item of result.activities) if(!byId.has(item.id)) byId.set(item.id,{...item,offset:start});
        return [...byId.values()];
      });
    } catch (failure) {
      if (!controller.signal.aborted) setActivityError((failure as Error).message);
    } finally { if(!controller.signal.aborted) setLoadingMore(false); }
  }

  async function importActivity() {
    if (!chosen || importing) return;
    setImporting(true);
    setImportError("");
    try {
      const result = await api(`/garmin/activities/${encodeURIComponent(chosen.id)}/import`, {
        method: "POST", body: JSON.stringify({ ...(manualDistance ? { manual_distance: true } : {}), ...(chosen.offset ? {offset:chosen.offset} : {}) }),
      });
      setActivities((items) => items?.filter((item) => item.id !== chosen.id) ?? []);
      close();
      go("/workouts/" + result.id);
    } catch (failure) {
      setImportError((failure as Error).message);
    } finally {
      setImporting(false);
    }
  }

  function activityCard(activity: GarminActivity) {
    return <>
      <p className="small muted">{activity.started_local
        ? `${dateFmt(activity.started_local.slice(0, 10))} · ${activity.started_local.slice(11, 16)}`
        : "Hora d’inici no disponible"}</p>
      <h3>{activityName(activity)}</h3>
      <p>Durada · {activityDuration(activity.duration_s)}
        {activity.distance_m !== undefined && <> · Distància · {fmt(activity.distance_m / 1000, 2)} km</>}
      </p>
    </>;
  }

  const expired = (status?.days_remaining ?? 0) < 0;
  const enabled = status?.available && status.configured && !expired;
  const tried = useRef(false);
  useEffect(() => {
    if (!status || tried.current) return;
    tried.current = true;
    if (enabled && automatic) void showActivities();
  }, [status, enabled, automatic]);
  const matches = activities?.filter(activity=>activity.category===category);
  const visible = matches?.slice(0,limits[category]);
  const buffered = (matches?.length ?? 0) > limits[category];
  let hint = "Comprovant l’estat de Garmin Connect…";
  if (error || (status?.configured && !status.available)) hint = unavailable;
  else if (expired) hint = "La clau ha caducat. Revisa-la a Dades d’usuari.";
  else if (status) hint = "Afegeix una clau a Dades d’usuari.";

  return (
    <div className="garmin-import-option">
      <button type="button" className={open ? "active" : ""} aria-pressed={open} disabled={!enabled} aria-describedby={enabled ? undefined : "garmin-import-hint"}
        onClick={showActivities}>
        <Watch size={18} aria-hidden="true" /> Importa de Garmin Connect
      </button>
      {!enabled && <p className="small muted" id="garmin-import-hint">{hint}</p>}
      {open && (
        <dialog ref={openDialog} className="modal panel native-dialog garmin-activities"
          aria-labelledby="garmin-activities-title"
          onCancel={(event) => {
            event.preventDefault();
            if (importing) return;
            if (chosen) setChosen(undefined);
            else close();
          }}>
          <h2 id="garmin-activities-title">{chosen ? "Importa l’activitat de Garmin" : "Activitats de Garmin Connect"}</h2>
          {chosen ? <>
            <div className="panel garmin-import-summary">{activityCard(chosen)}</div>
            {chosen.category === "treadmill" && (
              <div>
                <label className="garmin-confirm-distance">
                  <input type="checkbox" checked={manualDistance} disabled={importing}
                    onChange={(event) => setManualDistance(event.target.checked)} />
                  <span>Vaig introduir la distància final manualment al rellotge (opcional)</span>
                </label>
                {!manualDistance && <p className="muted small">Calibratge desconegut.</p>}
              </div>
            )}
            {importing && <p role="status">Recuperant el detall, el FIT i les dades vinculades de Garmin…</p>}
            <ErrorBox text={importError} />
            <div className="actions">
              <button type="button" className="secondary" disabled={importing}
                onClick={() => setChosen(undefined)}>Cancel·la</button>
              <button type="button" className="primary garmin-import-submit" disabled={importing} onClick={importActivity}>
                {importing ? "Important…" : importError ? "Torna-ho a provar" : "Importa l’activitat"}
              </button>
            </div>
          </> : <>
          <div className="segmented" role="tablist" aria-label="Tipus d’activitat">
            {(Object.keys(categories) as ActivityCategory[]).map((item) => (
              <button key={item} type="button" role="tab" id={`garmin-tab-${item}`}
                ref={(button) => { if (button) tabs.current[item] = button; }}
                aria-controls="garmin-activities-panel" aria-selected={category === item}
                tabIndex={category === item ? 0 : -1} className={category === item ? "active" : ""}
                onClick={() => setCategory(item)}
                onKeyDown={(event) => {
                  if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
                  event.preventDefault();
                  const next = item === "treadmill" ? "strength" : "treadmill";
                  setCategory(next);
                  tabs.current[next]?.focus();
                }}>
                {categories[item]}
              </button>
            ))}
          </div>
          <div role="tabpanel" id="garmin-activities-panel" aria-labelledby={`garmin-tab-${category}`}>
            {!visible ? (!activityError && <Loading />) : visible.length ? (
              <ul className="garmin-activity-list">
                {visible.map((activity) => (
                  <li key={activity.id}>
                    <button className="panel garmin-activity-card" type="button" onClick={() => {
                      setImportError("");
                      setManualDistance(false);
                      setChosen(activity);
                    }}>{activityCard(activity)}</button>
                  </li>
                ))}
              </ul>
            ) : offset !== null ? <p>No hi ha activitats pendents d’aquest tipus en aquest bloc.</p> : <p className="muted">Cap activitat recent de {categories[category].toLowerCase()} disponible.</p>}
            <ErrorBox text={activityError}/>
            {(buffered || offset!==null || activityError) && <button className="secondary" disabled={loadingMore}
              onClick={()=>{
                if(!buffered) void loadBlock(offset ?? 0);
                if(!activityError && (matches?.length ?? 0)>=limits[category])
                  setLimits(old=>({...old,[category]:old[category]+10}));
              }}>{loadingMore?"Carregant…":activityError?"Torna-ho a provar":"Carrega més activitats"}</button>}
            {!buffered && offset===null && !!visible?.length && <p className="small muted">Final de les activitats disponibles.</p>}
          </div>
          <div className="actions">
            <button type="button" className="secondary" onClick={close}>Tanca</button>
          </div>
          </>}
        </dialog>
      )}
    </div>
  );
}
