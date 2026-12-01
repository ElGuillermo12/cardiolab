import { useCallback, useId, useState } from "react";
import { Check, Pencil, Plus, Search, Trash2, X } from "lucide-react";
import { api } from "./data";
import { ErrorBox, Heading, Loading, useLoad } from "./ui";

type Role = "athlete" | "coach" | "guest";
type ManagedUser = {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
  role: Role;
  athlete_ids: number[];
  revision: number;
};
type Draft = Omit<ManagedUser, "id" | "revision"> & {
  id?: number;
  revision?: number;
  password: string;
};

const labels = {
  athlete: { section: "Esportistes", role: "Esportista", add: "Afegir esportista" },
  coach: { section: "Entrenadors", role: "Entrenador", add: "Afegir entrenador" },
  guest: { section: "Convidat", role: "Convidat", add: "Afegir convidat" },
} as const;
const roles: Role[] = ["athlete", "coach", "guest"];
const nameOf = (user: ManagedUser) =>
  [user.first_name, user.last_name].filter(Boolean).join(" ") || user.username;

function AthletePicker({ athletes, ids, disabled, update }: {
  athletes: ManagedUser[];
  ids: number[];
  disabled: boolean;
  update: (ids: number[]) => void;
}) {
  const [search, setSearch] = useState("");
  const searchId = useId();
  const assignedTitle = useId();
  const query = search.trim().toLocaleLowerCase("ca");
  const suggestion = (athlete: ManagedUser) => `${nameOf(athlete)} (${athlete.username})`;
  const matching = athletes
    .filter((athlete) => !ids.includes(athlete.id) && suggestion(athlete).toLocaleLowerCase("ca").includes(query))
    .sort((a, b) => b.id - a.id)
    .slice(0, 3);

  return (
    <div className="assignment-picker">
      <label htmlFor={searchId}>Cerca esportistes</label>
      <div className="athlete-search">
        <Search size={16} aria-hidden="true" />
        <input id={searchId} type="search" placeholder="Nom o nom d’usuari" value={search}
          disabled={disabled} onChange={(event) => setSearch(event.target.value)} />
      </div>
      {matching.length ? (
        <ul className="athlete-suggestions" aria-label="Suggeriments d’esportistes">
          {matching.map((athlete) => (
            <li key={athlete.id}>
              <button type="button" className="text-button" disabled={disabled}
                onClick={() => { update([...ids, athlete.id]); setSearch(""); }}>
                <Plus size={16} aria-hidden="true" /> {suggestion(athlete)}
              </button>
            </li>
          ))}
        </ul>
      ) : <p className="small muted">Cap esportista disponible amb aquesta cerca.</p>}
      <div className="assigned-athletes-section">
        <h3 id={assignedTitle}>Usuaris entrenats</h3>
        {ids.length > 0 ? (
          <ul className="assigned-athletes" aria-labelledby={assignedTitle}>
            {athletes.filter((athlete) => ids.includes(athlete.id)).map((athlete) => (
              <li className="panel" key={athlete.id}>
                <span>{suggestion(athlete)}</span>
                <button type="button" className="icon-button cancel-edit" disabled={disabled}
                  aria-label={`Retira ${suggestion(athlete)}`}
                  onClick={() => update(ids.filter((id) => id !== athlete.id))}>
                  <X size={16} aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        ) : <p className="small muted">Encara no hi ha cap usuari entrenat.</p>}
      </div>
    </div>
  );
}

export function Users() {
  const [version, setVersion] = useState(0);
  const { data: users, error: loadError } = useLoad<ManagedUser[]>("/users", version);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [deleting, setDeleting] = useState<ManagedUser | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const athletes = users?.filter((user) => user.role === "athlete") ?? [];
  const creating = draft && !draft.id ? draft : null;
  const openDialog = useCallback((dialog: HTMLDialogElement | null) => {
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  function startDraft(value: Draft) {
    setError("");
    setDraft(value);
  }
  function change(patch: Partial<Draft>) {
    setDraft((current) => current && { ...current, ...patch });
  }
  function cancelDraft() {
    setDraft(null);
    setError("");
  }
  async function save() {
    if (!draft || busy) return;
    setError("");
    if (!draft.username.trim() || ((!draft.id || draft.password) && draft.password.length < 12)) {
      setError("Indica un nom d’usuari i una contrasenya nova d’almenys 12 caràcters quan correspongui.");
      return;
    }
    setBusy(true);
    const body = { username: draft.username, role: draft.role, athlete_ids: draft.athlete_ids };
    try {
      await api(draft.id ? `/users/${draft.id}` : "/users", {
        method: draft.id ? "PUT" : "POST",
        body: JSON.stringify(draft.id ? {
          ...body, revision: draft.revision, password: draft.password || undefined,
          first_name: draft.first_name, last_name: draft.last_name,
        } : {
          ...body, first_name: draft.first_name, last_name: draft.last_name, password: draft.password,
        }),
      });
      setDraft(null);
      setVersion((value) => value + 1);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  async function remove() {
    if (!deleting || busy) return;
    setBusy(true);
    setError("");
    try {
      await api(`/users/${deleting.id}?revision=${deleting.revision}`, { method: "DELETE" });
      setDeleting(null);
      setVersion((value) => value + 1);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  function draftRow(value: Draft, section: Role) {
    const picker = value.role === "coach" && <AthletePicker
      athletes={athletes.filter((athlete) => athlete.id !== value.id)}
      ids={value.athlete_ids} disabled={busy} update={(athlete_ids) => change({ athlete_ids })}
    />;
    return (
      <tr key={value.id}>
        <td>
          <div className="user-draft-fields">
              <label>Nom<input value={value.first_name} maxLength={100} disabled={busy} onChange={(e) => change({ first_name: e.target.value })} /></label>
              <label>Cognoms<input value={value.last_name} maxLength={150} disabled={busy} onChange={(e) => change({ last_name: e.target.value })} /></label>
          </div>
        </td>
        <td>
          <div className="user-draft-fields">
            <label>Nom d’usuari<input value={value.username} autoComplete="off" maxLength={80} disabled={busy} onChange={(e) => change({ username: e.target.value })} /></label>
            <label>Contrasenya nova (opcional)<input type="password" autoComplete="new-password" value={value.password} disabled={busy} maxLength={1024} onChange={(e) => change({ password: e.target.value })} /></label>
          </div>
        </td>
        <td>
          <select
            aria-label="Rol"
            value={value.role}
            disabled={busy || value.role === "guest"}
            onChange={(e) => change({ role: e.target.value as Role, athlete_ids: [] })}
          >
            {value.role === "guest" ? <option value="guest">Convidat</option> : (
              <>
                <option value="athlete">Esportista</option>
                <option value="coach">Entrenador</option>
              </>
            )}
          </select>
          {section !== "coach" && picker}
        </td>
        {section === "coach" && <td>{picker}</td>}
        <td>
          <div className="actions">
            <button type="button" className="icon-button" aria-label="Desa els canvis" disabled={busy} onClick={save}><Check size={19} /></button>
            <button type="button" className="icon-button cancel-edit" aria-label="Cancel·la l’edició" disabled={busy} onClick={cancelDraft}><X size={19} /></button>
          </div>
        </td>
      </tr>
    );
  }

  return (
    <>
      <Heading title="Usuaris" description="Gestiona els comptes i els esportistes assignats a cada entrenador." />
      {!deleting && !creating && <ErrorBox text={error || loadError} />}
      {!users && !loadError && <Loading />}
      {users && roles.map((role) => {
        const group = users.filter((user) => user.role === role);
        return (
          <section className="panel detail-panel users-panel" key={role} aria-label={labels[role].section}>
            <div className="toolbar">
              <h2>{labels[role].section}</h2>
              <button
                type="button" className="secondary" aria-label={labels[role].add}
                disabled={Boolean(draft || deleting || (role === "guest" && group.length))}
                onClick={() => startDraft({ username: "", password: "", first_name: "", last_name: "", role, athlete_ids: [] })}
              >
                <Plus size={16} /> Afegir
              </button>
            </div>
            {!group.length ? <p className="muted small">Encara no hi ha cap compte en aquesta secció.</p> : (
              <div className="table-scroll">
                <table>
                  <thead><tr><th>Nom i cognoms</th><th>Nom d’usuari</th><th>Rol</th>{role === "coach" && <th>Esportistes assignats</th>}<th>Accions</th></tr></thead>
                  <tbody>
                    {group.map((user) => draft?.id === user.id ? draftRow(draft, role) : (
                      <tr key={user.id}>
                        <td>{nameOf(user)}</td>
                        <td>{user.username}</td>
                        <td>{role === "guest"
                          ? <select aria-label="Rol del convidat" disabled value="guest"><option value="guest">Convidat</option></select>
                          : labels[role].role}</td>
                        {role === "coach" && <td>{athletes.filter((athlete) => user.athlete_ids.includes(athlete.id))
                          .map((athlete) => `${nameOf(athlete)} (${athlete.username})`).join(", ") || "Cap assignació"}</td>}
                        <td>
                          <div className="actions">
                            <button type="button" className="icon-button" aria-label={`Edita ${user.username}`} disabled={Boolean(draft || deleting)} onClick={() => startDraft({ ...user, password: "" })}><Pencil size={17} /></button>
                            <button type="button" className="icon-button cancel-edit" aria-label={`Elimina ${user.username}`} disabled={Boolean(draft || deleting)} onClick={() => { setError(""); setDeleting(user); }}><Trash2 size={17} /></button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        );
      })}
      {creating && (
        <dialog
          ref={openDialog}
          className="modal panel create-user-dialog"
          aria-labelledby="create-user-title"
          onCancel={(event) => {
            event.preventDefault();
            if (!busy) cancelDraft();
          }}
        >
          <h2 id="create-user-title">{labels[creating.role].add}</h2>
          <ErrorBox text={error} />
          <form onSubmit={(event) => { event.preventDefault(); void save(); }}>
            {creating.role !== "guest" && (
              <div className="form-grid">
                <label>Nom<input value={creating.first_name} autoComplete="off" maxLength={100} disabled={busy} onChange={(e) => change({ first_name: e.target.value })} /></label>
                <label>Cognoms<input value={creating.last_name} autoComplete="off" maxLength={150} disabled={busy} onChange={(e) => change({ last_name: e.target.value })} /></label>
              </div>
            )}
            <label>Nom d’usuari<input value={creating.username} autoComplete="off" maxLength={80} disabled={busy} onChange={(e) => change({ username: e.target.value })} /></label>
            <label>Contrasenya<input type="password" autoComplete="new-password" value={creating.password} maxLength={1024} disabled={busy} onChange={(e) => change({ password: e.target.value })} /></label>
            {creating.role === "coach" && <AthletePicker athletes={athletes} ids={creating.athlete_ids} disabled={busy} update={(athlete_ids) => change({ athlete_ids })} />}
            <div className="actions">
              <button type="button" className="secondary" disabled={busy} onClick={cancelDraft}>Cancel·la</button>
              <button type="submit" className="primary" disabled={busy}>{busy ? "Creant…" : "Crea el compte"}</button>
            </div>
          </form>
        </dialog>
      )}
      {deleting && (
        <div className="modal-backdrop">
          <section className="modal panel" role="alertdialog" aria-modal="true" aria-labelledby="delete-user-title">
            <h2 id="delete-user-title">Vols eliminar el compte {deleting.username}?</h2>
            <p>{deleting.role === "guest"
              ? "Es tancaran les sessions del convidat i es conservarà la mostra."
              : "Se suprimiran les dades privades del compte i es retiraran les seves assignacions i sessions."}</p>
            <ErrorBox text={error} />
            <div className="actions">
              <button type="button" className="secondary" autoFocus disabled={busy} onClick={() => { setDeleting(null); setError(""); }}>Cancel·la</button>
              <button type="button" className="danger-button" disabled={busy} onClick={remove}>Elimina el compte</button>
            </div>
          </section>
        </div>
      )}
    </>
  );
}
