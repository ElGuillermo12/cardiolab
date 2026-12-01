import { useState } from "react";
import { api, dateFmt, fmt, shortDate } from "./data";
import { WeightForm } from "./sessions";
import { ErrorBox, Loading, Plot, useLoad } from "./ui";
import { useSport } from "./sport";

type Weight = { id: string; date: string; kg: number };

export function ProfileWeightHistory({ refresh }: { refresh: () => void }) {
  const [version, setVersion] = useState(0);
  const { data: weights, error } = useLoad<Weight[]>("/weights", version);
  const weightChange =
    weights && weights.length > 1
      ? weights[weights.length - 1].kg - weights[0].kg
      : null;

  return (
    <WeightHistory
      weights={weights}
      weightChange={weightChange}
      loadError={error}
      onChange={() => {
        setVersion((v) => v + 1);
        refresh();
      }}
    />
  );
}

export function WeightHistory({
  weights,
  weightChange,
  filtered = false,
  loadError = "",
  onChange,
}: {
  weights: Weight[] | null;
  weightChange: number | null;
  filtered?: boolean;
  loadError?: string;
  onChange: () => void;
}) {
  const { readOnly } = useSport();
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<Weight | null>(null);
  const [deleting, setDeleting] = useState<string | null>(null);
  const [error, setError] = useState("");

  return (
    <section className="panel detail-panel weight-history-card">
      <div className="section-heading">
        <h2>Evolució del pes</h2>
        {!readOnly && <button className="secondary" onClick={() => setAdding(true)}>
          Registra el pes
        </button>}
      </div>
      <ErrorBox text={loadError || (editing ? "" : error)} />
      {weights ? (
        <>
          <Plot
            title="Pes al llarg del temps"
            labels={weights.map((weight) => shortDate(weight.date))}
            series={[
              {
                label: "Pes",
                data: weights.map((weight) => weight.kg),
                color: "#13a38b",
              },
            ]}
            unit="kg"
            note={
              weights.length > 1
                ? `${weights.length} mesures. Canvi entre la primera i l’última${filtered ? " del període" : ""}: ${fmt(weightChange)} kg.`
                : weights.length === 1
                  ? "Una sola mesura: encara no es pot calcular l’evolució."
                  : filtered
                    ? "No hi ha pesatges en aquest període."
                    : "Encara no hi ha cap pesatge registrat."
            }
          />
          <h3>{filtered ? "Pesatges del període" : "Pesatges registrats"}</h3>
          {weights.map((weight) => (
            <div className="weight-row" key={weight.id}>
              <span>
                {dateFmt(weight.date)} · {fmt(weight.kg)} kg
              </span>
              {!readOnly && <div className="actions">
                <button
                  className="text-button"
                  onClick={() => {
                    setError("");
                    setEditing(weight);
                  }}
                >
                  Corregeix
                </button>
                <button
                  className="text-button"
                  onClick={() => {
                    setError("");
                    setDeleting(weight.id);
                  }}
                >
                  Suprimeix
                </button>
              </div>}
            </div>
          ))}
        </>
      ) : !loadError ? (
        <Loading />
      ) : null}
      {!readOnly && adding && (
        <WeightForm
          close={() => setAdding(false)}
          done={() => {
            setError("");
            onChange();
          }}
        />
      )}
      {!readOnly && editing && (
        <div className="modal-backdrop">
          <section
            className="modal panel"
            role="dialog"
            aria-modal="true"
            aria-label="Corregeix el pes"
          >
            <h2>Corregeix el pes</h2>
            <ErrorBox text={error} />
            <label>
              Data
              <input
                type="date"
                value={editing.date}
                onChange={(e) =>
                  setEditing({ ...editing, date: e.target.value })
                }
              />
            </label>
            <label>
              Pes (kg)
              <input
                type="number"
                step="0.1"
                value={editing.kg}
                onChange={(e) =>
                  setEditing({ ...editing, kg: Number(e.target.value) })
                }
              />
            </label>
            <div className="actions">
              <button
                className="secondary"
                onClick={() => {
                  setEditing(null);
                  setError("");
                }}
              >
                Cancel·la
              </button>
              <button
                className="primary"
                onClick={async () => {
                  try {
                    await api("/weights", {
                      method: "POST",
                      body: JSON.stringify(editing),
                    });
                    setEditing(null);
                    setError("");
                    onChange();
                  } catch (e: any) {
                    setError(e.message);
                  }
                }}
              >
                Desa el pes
              </button>
            </div>
          </section>
        </div>
      )}
      {!readOnly && deleting && (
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
              <button className="secondary" onClick={() => setDeleting(null)}>
                Cancel·la
              </button>
              <button
                className="danger-button"
                onClick={async () => {
                  try {
                    await api("/weights/" + deleting, { method: "DELETE" });
                    onChange();
                  } catch (e: any) {
                    setError(e.message);
                  }
                  setDeleting(null);
                }}
              >
                Suprimeix el pesatge
              </button>
            </div>
          </section>
        </div>
      )}
    </section>
  );
}
