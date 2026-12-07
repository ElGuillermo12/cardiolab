import { useCallback, useState, type FormEvent } from "react";
import { Watch } from "lucide-react";
import { api } from "./data";
import { ErrorBox, Loading, useLoad } from "./ui";

type GarminStatus = { available: boolean; configured: boolean };
const unavailable = "Garmin Connect no està disponible en aquesta instal·lació.";

export function GarminSettings() {
  const { data: status, error: loadError, setData } = useLoad<GarminStatus>("/garmin");
  const [pending, setPending] = useState<"save" | "test" | "remove">();
  const [confirming, setConfirming] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const openDialog = useCallback((dialog: HTMLDialogElement | null) => {
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const form = event.currentTarget;
    const key = String(new FormData(form).get("garmin_key") || "").trim();
    setError("");
    setMessage("");
    if (!key) {
      setError("Introdueix la clau API personal de Garmin.");
      return;
    }
    form.reset();
    setPending("save");
    try {
      setData(await api("/garmin", { method: "POST", body: JSON.stringify({ key }) }));
      setMessage("S’ha desat la clau personal de Garmin.");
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
      setMessage("S’ha eliminat la clau de Garmin.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPending(undefined);
    }
  }

  return (
    <section className="panel detail-panel garmin-settings" aria-labelledby="garmin-title">
      <h2 id="garmin-title">Garmin Connect</h2>
      {!confirming && <ErrorBox text={error || loadError} />}
      {message && <p className="notice success" role="status">{message}</p>}
      {!status && !loadError && <Loading />}
      {status && !status.available && <p className="muted">{unavailable}</p>}
      {status?.configured ? (
        <>
          <p>Clau desada</p>
          <div className="actions">
            <button type="button" className="secondary" disabled={!!pending || !status.available}
              onClick={testConnection}>
              {pending === "test" ? "Comprovant la connexió…" : "Prova la connexió"}
            </button>
            <button type="button" className="secondary" disabled={!!pending}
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

export function GarminImportOption() {
  const { data: status, error } = useLoad<GarminStatus>("/garmin");
  let hint = "Comprovant l’estat de Garmin Connect…";
  if (error) hint = unavailable;
  else if (status?.configured) hint = "Importació de Garmin pendent d’activar.";
  else if (status) hint = "Afegeix una clau a Dades d’usuari.";

  return (
    <div className="garmin-import-option">
      <button type="button" disabled aria-describedby="garmin-import-hint">
        <Watch size={18} aria-hidden="true" /> Importa de Garmin Connect
      </button>
      <p className="small muted" id="garmin-import-hint">{hint}</p>
    </div>
  );
}
