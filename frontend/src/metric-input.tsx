import { useState } from "react";
import { metrics } from "./data";

export const groups = [
  ["Dades generals", ["duration_s","distance_m","calories_kcal","aerobic_effect","anaerobic_effect","recovery_s"]],
  ["Cor i respiració", ["hr_min_bpm","hr_avg_bpm","hr_max_bpm","resp_min_bpm","resp_avg_bpm","resp_max_bpm"]],
  ["Ritme i moviment", ["speed_avg_kmh","speed_max_kmh","pace_avg_s_km","pace_best_s_km","incline_max_pct","elevation_gain_m"]],
  ["Potència i dinàmica de cursa", ["power_avg_w","power_max_w","cadence_spm","stride_m","vertical_oscillation_cm","ground_contact_ms","vertical_ratio_pct"]],
] as const;

export function applicable(key: string, modality = "treadmill") {
  if (key === "incline_max_pct") return modality === "treadmill";
  if (key === "elevation_gain_m") return modality === "outdoor";
  return modality !== "strength" || (key !== "distance_m" &&
    groups.slice(0,2).some(([,keys])=>keys.some(k=>k===key)));
}

type Props = { metric:string; label:string; value?:number|null; onChange:(value:number|null)=>void };
export function MetricInput({metric,label,value,onChange}:Props) {
  const [,unit,min,max] = metrics[metric];
  const pace = unit==="s/km";
  const parts = pace ? ["min","s"] : ["h","min","s"];
  const [values,setValues] = useState(()=>parts.map(part=>{
    if(value==null) return "";
    if(part==="h") return String(Math.floor(value/3600));
    if(part==="min") return String(Math.floor(value/60) % (pace?Infinity:60));
    return String(Number((value%60).toFixed(6)));
  }));
  if(unit!=="s" && !pace) {
    const scale=metric==="distance_m"?1000:1;
    const suffix=scale===1000?"km":unit;
    return <label>{label}{suffix && " ("+suffix+")"}
      <input type="number" step="any" min={min/scale} max={max/scale}
        value={value==null?"":value/scale}
        onChange={e=>onChange(e.target.value===""?null:Number((Number(e.target.value)*scale).toFixed(9)))}/>
    </label>;
  }
  return <fieldset className="time-entry">
    <legend>{label}{pace?" (min i s/km)":""}</legend>
    <div>{parts.map((part,index)=><label key={part}>{part}
      <input type="number" min={0} step={part==="s"?"any":1} placeholder="—"
        max={part==="s"?59.999999:part==="min"&&!pace?59:max/(part==="h"?3600:60)}
        aria-label={label+" ("+part+")"} value={values[index]} onChange={e=>{
          const next=values.slice();
          next[index]=e.target.value;
          setValues(next);
          onChange(next.every(v=>v==="")?null:next.reduce((sum,v)=>sum*60+Number(v),0));
        }}/>
    </label>)}</div>
  </fieldset>;
}
