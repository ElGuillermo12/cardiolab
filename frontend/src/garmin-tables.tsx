import { memo, useState } from "react";
import { ChevronLeft, ChevronRight, Download, FileSpreadsheet } from "lucide-react";
import { ErrorBox, Loading, useLoad } from "./ui";
import { useSport, withAthlete } from "./sport";

type Field = { id: string | number | null; unit: string | string[] | null; category?: string };
type Row = Record<string, unknown>;
export type Table = {
  id: string;
  title: string;
  source: string;
  category: string;
  fields: Record<string, Field>;
  rows: Row[];
  originals?: { raw: Row; derived: string[]; definition: string }[];
  count: number;
  page: number;
};

const titles: Record<string, string> = {
  definitions: "Definicions dels missatges FIT", record: "Mostres del rellotge", split: "Trams de l’activitat", split_summary: "Resum per tipus de tram",
  splitSummaries: "Classificació dels trams", time_in_zone: "Temps i límits de les zones",
  set: "Sèries de força", summarizedExerciseSets: "Resum dels exercicis",
  lap: "Voltes", workout_step: "Passos de l’entrenament", workout: "Pla de l’entrenament",
  device_info: "Dispositius i sensors", event: "Esdeveniments", battery: "Bateria del dispositiu",
  file_id: "Identificació del fitxer", file_creator: "Creació del fitxer", sport: "Disciplina",
  training_settings: "Configuració de l’entrenament", zones_target: "Configuració de les zones",
  timestamp_correlation: "Referències horàries", activity: "Activitat", session: "Sessió",
  workouts: "Entrenaments vinculats", user_profile: "Perfil registrat", device_settings: "Configuració del dispositiu",
};
const names: Record<string, string> = {
  running_cadence: "Cadència de cursa", total_fractional_cycles: "Fracció de cicle acumulada",
  total_strides: "Passades totals", cycles: "Cicles", total_ascent: "Ascens acumulat", total_descent: "Descens acumulat",
  enhanced_respiration_rate: "Freqüència respiratòria ampliada", minRespirationRate: "Respiració mínima",
  maxRespirationRate: "Respiració màxima", total_elapsed_time_ms: "Temps transcorregut en mil·lisegons",
  software_version: "Versió del programari", hardware_version: "Versió del maquinari",
  serial_number: "Número de sèrie", product: "Producte", product_name: "Nom del producte",
  event: "Esdeveniment", trigger: "Activador", source_type: "Tipus de font", sensor_position: "Posició del sensor",
  first_lap_index: "Índex de la primera volta", first_length_index: "Índex de la primera llargada",
  num_lengths: "Nombre de llargades", num_active_lengths: "Llargades actives", sport_profile_name: "Perfil esportiu",
  isManualActivity: "Activitat manual", isFavorite: "Preferida", favorite: "Preferida",
  hasImages: "Amb imatges", hasVideo: "Amb vídeo", isOriginal: "Original", isParent: "Activitat principal",
  parentTypeId: "Identificador del tipus principal", formatKey: "Format", formatId: "Identificador del format",
  differenceBodyBattery: "Variació de Body Battery", isElevationCorrected: "Altitud corregida",
  elevationCorrected: "Altitud corregida",
  activityUUID: "Identificador únic de l’activitat", lastUpdateDate: "Última actualització", uploadedDate: "Data de pujada",
  timeZone: "Fus horari", end_time: "Final", beginTimestamp: "Instant d’inici", manualActivity: "Activitat manual",
  avgStepLength: "Longitud mitjana del pas", avgStepFrequency: "Cadència mitjana", avgVerticalRatio: "Ràtio vertical mitjana",
  maxDistance: "Distància màxima", maxDistanceWithPrecision: "Distància màxima amb decimals",
  moderateIntensityMinutes: "Intensitat moderada", vigorousIntensityMinutes: "Intensitat alta",
  maxDoubleCadence: "Cadència doble màxima", averageTemperature: "Temperatura mitjana",
  minTemperature: "Temperatura mínima", maxTemperature: "Temperatura màxima", waterEstimated: "Pèrdua de líquid estimada",
  trainingEffectLabel: "Efecte principal de l’entrenament", trainingLoad: "Càrrega d’entrenament",
  aerobicTrainingEffectMessage: "Descripció de l’efecte aeròbic", anaerobicTrainingEffectMessage: "Descripció de l’efecte anaeròbic",
  minActivityLapDuration: "Durada de la volta més curta", noOfSplits: "Nombre de trams",
  num_splits: "Nombre de trams", num_laps: "Nombre de voltes", num_sessions: "Nombre de sessions",
  metabolic_calories: "Calories metabòliques", total_moving_time: "Temps en moviment", total_cycles: "Cicles totals",
  altitude: "Altitud", enhanced_altitude: "Altitud", accumulated_power: "Potència acumulada",
  normalized_power: "Potència normalitzada", intensity: "Intensitat", intensity_factor: "Factor d’intensitat",
  functional_threshold_power: "Potència de llindar funcional", resting_heart_rate: "FC en repòs",
  stance_time_percent: "Percentatge de contacte amb el terra", stance_time_balance: "Equilibri del contacte amb el terra",
  total_training_effect: "Efecte de l’entrenament", total_anaerobic_training_effect: "Efecte anaeròbic",
  battery_level: "Nivell de bateria", battery_status: "Estat de la bateria", battery_voltage: "Tensió de la bateria",
  event_type: "Tipus d’esdeveniment", event_group: "Grup d’esdeveniments", lap_trigger: "Inici de volta",
  device_type: "Tipus de dispositiu", device_index: "Índex del dispositiu", sensors: "Sensors",
  message_id: "Identificador del missatge", message_name: "Missatge", definition: "Definició",
  fields: "Camps declarats", developer_fields: "Camps de desenvolupador",
  activityId: "Identificador de l’activitat", activityName: "Nom de l’activitat", typeKey: "Tipus", typeId: "Codi del tipus",
  startTimeLocal: "Inici local", startTimeGMT: "Inici UTC", endTimeGMT: "Final UTC", start_time: "Inici",
  timestamp: "Instant", local_timestamp: "Instant local", duration: "Durada", total_timer_time: "Durada del cronòmetre",
  elapsedDuration: "Temps transcorregut", total_elapsed_time: "Temps transcorregut", movingDuration: "Temps en moviment",
  distance: "Distància", total_distance: "Distància total", calories: "Calories estimades", total_calories: "Calories totals",
  bmrCalories: "Calories basals", averageHR: "FC mitjana", maxHR: "FC màxima", minHR: "FC mínima", heart_rate: "Freqüència cardíaca",
  avg_heart_rate: "FC mitjana", max_heart_rate: "FC màxima", min_heart_rate: "FC mínima",
  hr_zone_high_boundary: "Límits superiors de les zones", time_in_hr_zone: "Temps per zona cardíaca",
  time_in_power_zone: "Temps per zona de potència", power_zone_high_boundary: "Límits de potència",
  reference_mesg: "Referència", reference_index: "Índex de referència",
  speed: "Velocitat", enhanced_speed: "Velocitat estimada", averageSpeed: "Velocitat mitjana", maxSpeed: "Velocitat màxima",
  averageMovingSpeed: "Velocitat mitjana en moviment", avg_speed: "Velocitat mitjana", max_speed: "Velocitat màxima",
  enhanced_avg_speed: "Velocitat mitjana", enhanced_max_speed: "Velocitat màxima",
  cadence: "Cadència", fractional_cadence: "Fracció de cadència", averageRunCadence: "Cadència mitjana",
  maxRunCadence: "Cadència màxima", averageRunningCadenceInStepsPerMinute: "Cadència mitjana",
  maxRunningCadenceInStepsPerMinute: "Cadència màxima", steps: "Passos", step_length: "Longitud del pas",
  avgStrideLength: "Longitud mitjana del pas", strideLength: "Longitud del pas", stance_time: "Contacte amb el terra",
  groundContactTime: "Contacte amb el terra", avgGroundContactTime: "Contacte mitjà amb el terra",
  vertical_oscillation: "Oscil·lació vertical", vertical_ratio: "Ràtio vertical", verticalRatio: "Ràtio vertical",
  verticalOscillation: "Oscil·lació vertical", avgVerticalOscillation: "Oscil·lació vertical mitjana",
  power: "Potència", avgPower: "Potència mitjana", averagePower: "Potència mitjana", maxPower: "Potència màxima",
  minPower: "Potència mínima", normalizedPower: "Potència normalitzada", normPower: "Potència normalitzada",
  trainingEffect: "Efecte d’entrenament", aerobicTrainingEffect: "Efecte aeròbic", anaerobicTrainingEffect: "Efecte anaeròbic",
  split_type: "Tipus de tram", splitType: "Tipus de tram", lapCount: "Nombre de voltes", totalSets: "Sèries totals",
  activeSets: "Sèries actives", set_type: "Tipus de sèrie", sets: "Sèries", weight: "Pes", category: "Categoria",
  maxWeight: "Càrrega màxima", totalReps: "Repeticions totals", totalExerciseReps: "Repeticions totals",
  repetitions: "Repeticions", reps: "Repeticions", volume: "Volum", temperature: "Temperatura", sport: "Esport",
  sub_sport: "Modalitat", activity_type: "Tipus d’activitat", message_index: "Índex del missatge", workouts: "Entrenaments vinculats",
  respiration_rate: "Freqüència respiratòria", avgRespirationRate: "Respiració mitjana", averageRespirationRate: "Respiració mitjana",
  total_work: "Treball total", totalWork: "Treball total", active_time: "Temps actiu", manufacturer: "Fabricant",
};
function label(key: string) {
  const name = key.split(".").at(-1)!;
  if (Object.hasOwn(names, name)) return names[name];
  const zone = /^(hr|power)TimeInZone_(\d+)$/.exec(name);
  if (zone) return `Temps a la zona ${zone[2]} de ${zone[1] === "hr" ? "freqüència cardíaca" : "potència"}`;
  const aggregate = /^(?:enhanced_)?(min|max|avg)_(.+)$/.exec(name);
  if (aggregate && Object.hasOwn(names, aggregate[2])) {
    const operation = { min: "Mínim", max: "Màxim", avg: "Mitjana" }[aggregate[1]];
    return `${names[aggregate[2]]} · ${operation}`;
  }
  return (/^\d+$/.test(name) ? `Camp ${name}` : key);
}

export const exportPath = (path: string, format: string, athleteId?: number, table?: string) =>
  withAthlete(`/api${path}/export?format=${format}${table ? "&table=" + encodeURIComponent(table) : ""}`, athleteId);

function formatCell(row: Row, key: string) {
  if (!Object.hasOwn(row, key)) return <span className="muted">Absent</span>;
  if (row[key] === null) return <span className="muted">Buit</span>;
  if (row[key] === "") return <span className="muted">Cadena buida</span>;
  if (typeof row[key] === "string") return String(row[key]);
  return JSON.stringify(row[key]);
}

function FieldName({ name, field }: { name: string; field: Field }) {
  const title = label(name);
  return <>{title}
    <small>{title !== name && name}{typeof field.id === "number" && String(field.id) !== name && ` · #${field.id}`}</small>
  </>;
}

function unit(field: Field) {
  return Array.isArray(field.unit) ? field.unit.join(" / ") : field.unit || "Unitat no confirmada";
}

function tableName(table: Table) {
  const name = table.title.split(" · ")[0];
  return Object.hasOwn(titles, name) ? titles[name] : (/^\d+$/.test(name) ? `Missatge FIT ${name}` : name);
}

function Csv({ path, table }: { path: string; table: Table }) {
  const { athleteId } = useSport();
  return <a className="button secondary" href={exportPath(path, "csv", athleteId, table.id)} download>
    <Download size={15}/>CSV · {tableName(table)}
  </a>;
}

function PagedTable({ table, path }: { table: Table; path: string }) {
  const [page, setPage] = useState(1);
  const { data: selected, error } = useLoad<Table>(
    page === 1 ? null : `${path}/table?table=${encodeURIComponent(table.id)}&page=${page}`,
  );
  const data = page === 1 ? table : selected?.page === page ? selected : null;
  const fields = Object.entries(table.fields);
  const pages = Math.ceil(table.count / 20);
  return <section className="panel garmin-field-card">
    <div className="garmin-header">
      <div><h3>{tableName(table)}</h3>
        <p className="small muted">{table.source} · {table.title} · {table.count} files · {fields.length} camps</p>
      </div>
      <Csv path={path} table={table}/>
    </div>
    {error && page > 1 ? <ErrorBox text={error} /> : !data ? <Loading /> :
      <div className="garmin-table-scroll" key={page} tabIndex={0} role="region" aria-label={`Taula ${table.title}`}>
        <table className="series-table">
          <thead><tr><th>Fila</th>{fields.map(([key, field]) =>
            <th key={key}><FieldName name={key} field={field}/><small>{unit(field)}</small></th>)}</tr></thead>
          <tbody>{data.rows.map((row, i) => <tr key={i}>
            <th scope="row">{(page - 1) * 20 + i + 1}
              {data.originals && <small>Def. {data.originals[i].definition}</small>}</th>
            {fields.map(([key]) => <td key={key}>{formatCell(row, key)}
              <Original table={data} index={i} name={key}/></td>)}
          </tr>)}</tbody>
        </table>
      </div>}
    {pages > 1 && <div className="actions garmin-pagination">
      <button type="button" className="secondary" disabled={page === 1} onClick={() => setPage(page - 1)}><ChevronLeft size={15}/>Anterior</button>
      <label>Pàgina <select aria-label={`Pàgina de ${tableName(table)}`} value={page} onChange={e => setPage(+e.target.value)}>
        {Array.from({ length: pages }, (_, i) => <option key={i} value={i+1}>{i+1}</option>)}
      </select> de {pages}</label>
      <button type="button" className="secondary" disabled={page === pages} onClick={() => setPage(page + 1)}>Següent<ChevronRight size={15}/></button>
    </div>}
  </section>;
}

function Original({ table, index, name }: { table: Table; index: number; name: string }) {
  const row = table.originals?.[index];
  if (!row) return null;
  if (row.derived.includes(name)) return <small>Derivat pel lector FIT</small>;
  if (!Object.hasOwn(row.raw, name) || JSON.stringify(row.raw[name]) === JSON.stringify(table.rows[index][name])) return null;
  return <small>Original · {formatCell(row.raw, name)}</small>;
}

export const CategoryTables = memo(function CategoryTables({ path, tables, category, title }: {
  path: string; tables: Table[]; category: string; title: string;
}) {
  const fields = tables.filter(table => table.count === 1).flatMap(table =>
    Object.entries(table.fields).filter(([, field]) => (field.category ?? table.category) === category)
      .map(([name, field]) => ({ name, field, table })));
  fields.sort((a, b) => label(a.name).localeCompare(label(b.name), "ca", { numeric: true }));
  const sources = [...new Set(fields.map(entry => entry.table))];
  const repeated = tables.filter(table => table.count > 1 && table.category === category);
  return <>
    {fields.length > 0 && <section className="panel garmin-field-card">
      <h3><FileSpreadsheet size={18}/> {title} · valors per font</h3>
      <p className="small muted">{fields.length} camps · {sources.length} taules</p>
      <div className="garmin-table-scroll" role="region" tabIndex={0} aria-label={title}>
        <table className="field-comparison">
          <thead><tr><th>Mètrica</th><th>Valor</th><th>Font</th></tr></thead>
          <tbody>{fields.map(({ name, field, table }) => <tr key={table.id + ":" + name}>
            <th scope="row"><FieldName name={name} field={field}/></th>
            <td>{formatCell(table.rows[0], name)} <small>{unit(field)}</small><Original table={table} index={0} name={name}/></td>
            <td><span className="badge">{table.source}</span>{table.title !== table.source && <small>{table.title}</small>}
              {table.originals && <small>Def. {table.originals[0].definition}</small>}</td>
          </tr>)}</tbody>
        </table>
      </div>
      <div className="actions">{sources.map(table => <Csv key={table.id} table={table} path={path}/>)}</div>
    </section>}
    {repeated.map(table => <PagedTable key={table.id} path={path} table={table}/>)}
  </>;
});
