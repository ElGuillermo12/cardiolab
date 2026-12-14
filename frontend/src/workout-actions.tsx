import { useRef, useState } from "react";
import { SlidersHorizontal, Download, FileJson, RefreshCw, Pencil, Trash2, Target } from "lucide-react";
import { api, go, type Entry } from "./data";
import { useSport, withAthlete } from "./sport";
import { ErrorBox } from "./ui";

export function WorkoutActions({ entry, identifier }: { entry: Entry; identifier: string }) {
  const { readOnly, athleteId } = useSport();
  const menu = useRef<HTMLDetailsElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const [action, setAction] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [plan, setPlan] = useState("");
  const path = "/workouts/" + encodeURIComponent(identifier);
  const archive = entry.garmin_import || entry.fit_import;
  const formats = archive ? [["json","JSON complet per a l’entrenador"],["zip","Totes les taules CSV (ZIP)"],["fit","FIT original"]]
    : [["json","JSON de la sessió"],["csv","CSV de la sessió"]];
  function open(kind: string) {
    menu.current!.open = false;
    setError("");
    setPlan(entry.document?.plan ? JSON.stringify(entry.document.plan, null, 2) : "");
    setAction(kind);
    dialog.current!.showModal();
  }
  async function submit() {
    setBusy(true);
    setError("");
    try {
      if (action === "plan") {
        const value = plan.trim() ? JSON.parse(plan) : null;
        await api(path + "/plan", {method:"PUT", body:JSON.stringify({revision:entry.revision, plan:value})});
      } else {
        const refresh = action === "refresh";
        await api(path + (refresh ? "/refresh" : "") + "?revision=" + entry.revision,
          {method: refresh ? "POST" : "DELETE"});
        if (!refresh) return go("/workouts");
      }
      location.reload();
    } catch (e) {
      setError(e instanceof SyntaxError ? "Revisa la sintaxi del JSON." : (e as Error).message);
    } finally { setBusy(false); }
  }
  return <>
    <details className="workout-actions" ref={menu}
      onKeyDown={e=>{if(e.key==="Escape") e.currentTarget.open=false;}}
      onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget)) e.currentTarget.open=false;}}>
      <summary className="button primary"><SlidersHorizontal size={17}/>Accions</summary>
      <div className="panel">
        {!readOnly && <>
          <p className="eyebrow">Gestió de l’entrenament</p>
          {entry.garmin_import && <button onClick={()=>open("refresh")}><RefreshCw/>Actualitza des de Garmin</button>}
          {!archive && <a href={"#"+path+"/edit"}><Pencil/>Edita l’entrenament</a>}
          <button onClick={()=>open("plan")}><Target/>Objectius en JSON</button>
          <button className="remove" onClick={()=>open("delete")}><Trash2/>Elimina l’entrenament</button>
        </>}
        <p className="eyebrow">Exportació de dades</p>
        {formats.map(([format,label])=><a key={format} download
          href={withAthlete("/api"+path+(archive?"/garmin":"")+"/export?format="+format, athleteId)}>
          {format==="json"?<FileJson/>:<Download/>}{label}</a>)}
      </div>
    </details>
    <dialog role="alertdialog" aria-labelledby="operation-title" className="native-dialog modal panel" ref={dialog}
      onCancel={e=>{if(busy)e.preventDefault()}}>
      <h2 id="operation-title">{action==="plan"?"Objectius de la sessió":action==="refresh"?"Vols actualitzar des de Garmin?":"Vols suprimir aquesta sessió?"}</h2>
      {action==="plan" ? <label>Enganxa el pla JSON o deixa el camp buit per retirar els objectius.
        <textarea rows={9} value={plan} onChange={e=>setPlan(e.target.value)}/></label>
        : <p>{action==="refresh"?"Se substituiran els resultats i el FIT. Es conservaran els objectius, la valoració i els adjunts.":"S’eliminaran la sessió i els seus vincles amb els fitxers. Aquesta acció no es pot desfer."}</p>}
      <ErrorBox text={error}/>
      <div className="actions">
        <button disabled={busy} className="secondary" onClick={()=>dialog.current?.close()}>Cancel·la</button>
        <button disabled={busy} className={action==="delete"?"danger-button":"primary"} onClick={submit}>
          {busy?"Processant…":action==="plan"?"Desa els objectius":action==="refresh"?"Actualitza":"Suprimeix la sessió"}</button>
      </div>
    </dialog>
  </>;
}
