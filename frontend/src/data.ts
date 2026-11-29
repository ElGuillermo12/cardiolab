export type Target = {
  kind: "exact" | "range" | "min" | "max";
  value: number | null;
  min: number | null;
  max: number | null;
  rule: "match" | "at_least" | "at_most" | "neutral";
};
export type Metric = {
  value: number;
  source: string;
  kind: string;
  file?: string | null;
  alternatives?: Metric[];
};
export type Segment = {
  id: string;
  planned_id?: string | null;
  start_s: number;
  end_s: number;
  activity: string;
  source: string;
  evidence?: string | null;
  speed_kmh?: number | null;
  incline_pct?: number | null;
  hr_avg_bpm?: number | null;
};
export type Doc = {
  schema_version: 1;
  id: string;
  local_date: string;
  local_time?: string | null;
  occurred_at?: string | null;
  timezone?: string | null;
  date_source?: string | null;
  garmin_id?: string | null;
  modality?: string;
  status: string;
  plan: null | {
    objective?: string | null;
    description?: string | null;
    instructions?: string | null;
    targets: Record<string, Target | null>;
    segments: any[];
  };
  resultado: {
    metrics: Record<string, Metric | null>;
    segments: Segment[];
    samples: Record<
      string,
      {
        time_s: number;
        value: number | null;
        source: string;
        gap_before?: boolean;
      }[]
    >;
    recovery: any[];
    changes?: string | null;
    observations?: string | null;
    assessment?: { text?: string | null; status: string } | null;
  };
};
export type Attachment = {
  id?: string;
  filename: string;
  mime: string;
  size: number;
  role: string;
};
export type Entry = {
  document: Doc;
  revision: number;
  attachments: Attachment[];
  comparisons: Record<
    string,
    { difference: number | null; status: string; label: string }
  >;
  activity: {
    walk_s: number | null;
    run_s: number | null;
    longest_run_s: number | null;
    complete: boolean;
    covered_s: number;
    duration_s: number | null;
  };
};
export const metrics: Record<string, [string, string, number, number]> = {
  duration_s: ["Durada", "s", 0, 86400],
  distance_m: ["Distància", "m", 0, 500000],
  calories_kcal: ["Calories estimades", "kcal", 0, 20000],
  hr_avg_bpm: ["FC mitjana", "bpm", 20, 260],
  hr_max_bpm: ["FC màxima", "bpm", 20, 260],
  speed_avg_kmh: ["Velocitat mitjana", "km/h", 0, 60],
  speed_max_kmh: ["Velocitat màxima", "km/h", 0, 60],
  pace_avg_s_km: ["Ritme mitjà", "s/km", 0, 7200],
  pace_best_s_km: ["Millor ritme", "s/km", 0, 7200],
  incline_max_pct: ["Pendent màxim de cinta", "%", -30, 50],
  elevation_gain_m: ["Desnivell positiu", "m", 0, 20000],
  cadence_spm: ["Cadència", "passos/min", 0, 300],
  stride_m: ["Longitud de passa", "m", 0, 5],
  vertical_oscillation_cm: ["Oscil·lació vertical", "cm", 0, 30],
  ground_contact_ms: ["Contacte amb el terra", "ms", 0, 2000],
  vertical_ratio_pct: ["Ràtio vertical", "%", 0, 50],
  aerobic_effect: ["Efecte aeròbic", "", 0, 5],
  anaerobic_effect: ["Efecte anaeròbic", "", 0, 5],
  recovery_s: ["Temps de recuperació estimat", "s", 0, 604800],
};
export const labels: Record<string, string> = {
  completed: "Completada",
  partial: "Parcial",
  interrupted: "Interrompuda",
  favorable: "Favorable",
  mixed: "Punt a revisar",
  unfavorable: "Desfavorable",
  neutral: "Sense valoració",
  garmin: "Garmin",
  treadmill: "Cinta",
  outdoor: "Exterior",
  user: "Usuari",
  calculated: "Càlcul",
  unknown: "No registrat",
  observed: "Observat",
  estimated: "Estimat",
  walk: "Caminar",
  run: "Córrer",
  rest: "Pausa",
  exact: "Valor concret",
  range: "Rang",
  min: "Mínim",
  max: "Màxim",
  match: "Ajust al valor",
  at_least: "Com a mínim",
  at_most: "Com a màxim",
};
export const fmt = (n: number | null | undefined, digits = 1) =>
  n == null
    ? "No registrat"
    : new Intl.NumberFormat("ca-ES", { maximumFractionDigits: digits }).format(
        n,
      );
export const dateFmt = (d: string) =>
  new Intl.DateTimeFormat("ca-ES", {
    day: "numeric",
    month: "long",
    year: "numeric",
  }).format(new Date(d + "T12:00:00"));
export const shortDate = (d: string) =>
  new Intl.DateTimeFormat("ca-ES", { day: "numeric", month: "short" }).format(
    new Date(d + "T12:00:00"),
  );
export const today = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};
export const val = (d: Doc, k: string) => d.resultado.metrics[k]?.value;
export const formatDuration = (seconds: number | null | undefined) => {
  if (seconds == null) return "No registrat";
  const totalMinutes = Math.floor(seconds / 60);
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  return hours > 0 ? `${hours} h ${minutes} min` : `${minutes} min`;
};
export const formatMetric = (d: Doc, k: string) => {
  const v = val(d, k);
  if (v == null) return "No registrat";
  if (k === "duration_s") return formatDuration(v);
  if (k === "distance_m") return `${fmt(v / 1000, 2)} km`;
  return `${fmt(v)} ${metrics[k][1]}`.trim();
};
export const targetText = (t: Target) =>
  t.kind === "range"
    ? `${fmt(t.min)} – ${fmt(t.max)}`
    : `${t.kind === "min" ? "≥ " : t.kind === "max" ? "≤ " : ""}${fmt(t.value)}`;
export const go = (route: string) => {
  window.location.hash = route;
};
let csrf = "";
export const setCsrf = (token: string) => {
  csrf = token;
};
export async function api(path: string, options: RequestInit = {}) {
  const headers = new Headers(options.headers);
  if (options.body && !(options.body instanceof FormData))
    headers.set("Content-Type", "application/json");
  if (options.method && options.method !== "GET")
    headers.set("X-CSRF-Token", csrf);
  let r: Response;
  try {
    r = await fetch("/api" + path, {
      ...options,
      headers,
      credentials: "same-origin",
    });
  } catch {
    throw new Error(
      "No s’ha pogut connectar amb CardioLab. Comprova la connexió.",
    );
  }
  if (!r.ok) {
    const data = await r.json().catch(() => ({}));
    if (r.status === 401 && path != "/login")
      window.dispatchEvent(new Event("session-expired"));
    throw new Error(data.detail || "No s’ha pogut completar l’operació.");
  }
  return r.status === 204 ? null : r.json();
}
export const emptyDoc = (): Doc => ({
  schema_version: 1,
  id: crypto.randomUUID(),
  local_date: today(),
  status: "completed",
  modality: "treadmill",
  plan: null,
  resultado: {
    metrics: {},
    segments: [],
    samples: {},
    recovery: [],
    assessment: null,
  },
});
