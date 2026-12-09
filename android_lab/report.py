"""Stable human and machine readable performance reports."""
import json
import pathlib

DEFAULT_BUDGETS={"janky_percentage_warning":5.0,"memory_growth_warning_mb":50.0,"thermal_warning_status":3,"cpu_warning_percent":80.0}

def build_report(manifest,metrics,budgets=None):
 b={**DEFAULT_BUDGETS,**(budgets or {})}; samples=metrics.get("samples",[]); checkpoints=metrics.get("gfxinfo_checkpoints",[]); gfx=[x["gfxinfo"] for x in checkpoints if x.get("gfxinfo",{}).get("status")=="measured"]
 cpu=[s["cpu"].get("process_cpu_percent") for s in samples if s.get("cpu",{}).get("process_cpu_percent") is not None]; delta=metrics.get("memory_delta_mb"); health=metrics.get("health",{}); thermal=[s["thermal"].get("status_code") for s in samples if s.get("thermal",{}).get("status_code") is not None]
 measured=bool(gfx or cpu or delta is not None); status="inconclusive" if measured else "unsupported"
 if measured: status="healthy"
 breaches=any(g.get("janky_percentage",0)>b["janky_percentage_warning"] for g in gfx) or (delta is not None and delta>b["memory_growth_warning_mb"]) or (cpu and max(cpu)>b["cpu_warning_percent"]) or (thermal and max(thermal)>=b["thermal_warning_status"])
 if health.get("crashes",0) or health.get("anrs",health.get("ans",0)) or any(g.get("janky_percentage",0)>2*b["janky_percentage_warning"] for g in gfx): status="regression"
 elif breaches: status="warning"
 if not samples and not measured: status="inconclusive" if metrics.get("coverage") else "unsupported"
 device=manifest.get("device",{}); package=manifest.get("package_info",{}); phases=metrics.get("phase_summaries",{})
 lines=["# Android performance session","",f"**Status: {status}**","","## Device/environment",f"- Device: {device.get('manufacturer')} {device.get('model')} ({manifest.get('serial')})",f"- Android: {device.get('android_release')} / API {device.get('api_level')}; refresh: {device.get('refresh_hz')} Hz",f"- GPU renderer: {device.get('gpu_renderer') or 'unavailable'}","","## App package/version",f"- Package: {manifest.get('package')}; version {package.get('version_name') or 'unavailable'} ({package.get('version_code') or 'unknown'})","","## Session duration",f"- {manifest.get('duration_seconds')} seconds","","## Measurement coverage",f"- {json.dumps(metrics.get('coverage',{}),sort_keys=True)}",f"- CPU/memory/thermal sampled each interval; gfxinfo captured at baseline, idle boundary, and finish checkpoints ({len(checkpoints)} checkpoints).","","## Rendering",f"- Latest checkpoint: {gfx[-1].get('total_frames') if gfx else 'unavailable'} frames; janky {gfx[-1].get('janky_percentage') if gfx else 'unavailable'}%; p50/p95/p99 {('/'.join(str(gfx[-1].get(k)) for k in ('p50_ms','p95_ms','p99_ms'))+' ms') if gfx else 'unavailable'}.",f"- Warning threshold: janky percentage > {b['janky_percentage_warning']}%. gfxinfo timing is not display presentation timing.","","## CPU behavior (baseline/during/idle)"]
 for phase in ("baseline","during-workflow","idle"):
  p=phases.get(phase,{}); lines.append(f"- {phase}: mean {p.get('cpu_mean_percent') if p.get('cpu_mean_percent') is not None else 'unavailable'}%; {p.get('sample_count',0)} samples.")
 lines += ["",f"## Memory behavior",f"- {metrics.get('memory_interpretation')} Delta compares last sampled Total PSS with baseline; warning threshold > {b['memory_growth_warning_mb']} MB.","- Android/OEM PSS accounting can vary.","","## Battery observations",f"- Latest level: {metrics.get('metric_records',{}).get('battery_level',{}).get('value','unavailable')}%; temperature: {metrics.get('metric_records',{}).get('battery_temperature',{}).get('value','unavailable')} C. App power attribution is unsupported.","","## Thermal observations",f"- Latest status: {metrics.get('metric_records',{}).get('thermal_status',{}).get('value','unavailable')}; warning at numeric status >= {b['thermal_warning_status']}. Device status does not prove CPU/GPU throttling.","","## Crashes/ANRs/restarts",f"- {health.get('crashes','unavailable')} / {health.get('anrs',health.get('ans','unavailable'))} / {health.get('restarts','unavailable')} events in bounded logcat scan.","","## Idle behavior",f"- Idle samples: {phases.get('idle',{}).get('sample_count',0)}; baseline and during-workflow observations are separated in phase summaries.","","## Warnings/limitations","- Thresholds are investigation triggers, not certification or an overall PASS.","- CPU readings are sampled snapshots. Logs may omit events outside retained buffers.","","## Raw evidence links","- [gfxinfo checkpoints](raw/gfxinfo/)","- [memory](raw/meminfo/)","- [CPU](raw/cpu/)","- [thermal](raw/thermal/)","- [battery](raw/battery/)","- [health logcat](raw/logcat/crash.txt)","","## Recommended next steps","- Repeat on representative devices and compare equivalent workflows.","- Investigate threshold breaches with app profiling and a validated Perfetto trace.",""]
 return "\n".join(lines)

def write_report(out,manifest,metrics):
 out=pathlib.Path(out); p=out/"budgets.json"; text=build_report(manifest,metrics,json.loads(p.read_text()) if p.exists() else None); (out/"report.md").write_text(text,encoding="utf-8"); return text

def compare(a,b):
 def read(p): return json.loads((pathlib.Path(p)/"metrics.json").read_text())
 x,y=read(a),read(b); results={}
 for key in ("memory_delta_mb","janky_percentage","p95_ms"):
  def value(d):
   if key=="memory_delta_mb": return d.get(key)
   vals=[q.get("gfxinfo",{}).get(key) for q in d.get("gfxinfo_checkpoints",[]) if q.get("gfxinfo",{}).get("status")=="measured"]
   return vals[-1] if vals else None
  av,bv=value(x),value(y); diff=round(bv-av,3) if av is not None and bv is not None else None
  results[key]={"baseline":av,"candidate":bv,"absolute_delta":diff,"percent_delta":round(100*diff/abs(av),3) if diff is not None and av else None,"status":"measured" if diff is not None else "inconclusive"}
 classification="inconclusive" if any(v["status"]!="measured" for v in results.values()) else "regression" if any(v["absolute_delta"]>0 for v in results.values()) else "healthy"
 result={"schema_version":1,"baseline":str(a),"candidate":str(b),"classification":classification,"deltas":results}; target=pathlib.Path(b)/"comparisons"; target.mkdir(parents=True,exist_ok=True); (target/(pathlib.Path(a).name+"-comparison.json")).write_text(json.dumps(result,indent=2),encoding="utf-8"); return result
