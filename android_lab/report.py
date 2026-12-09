import json, pathlib
DEFAULT_BUDGETS={"janky_percentage_warning":5.0,"memory_growth_warning_mb":50.0,"thermal_warning_status":3}
def build_report(manifest,metrics,budgets=None):
 b={**DEFAULT_BUDGETS,**(budgets or {})}; samples=metrics.get("samples",[]); gfx=[s["gfxinfo"] for s in samples if s.get("gfxinfo",{}).get("status")=="measured"]
 cpu=[s["cpu"].get("process_cpu_percent") for s in samples if s.get("cpu",{}).get("process_cpu_percent") is not None]
 mem=metrics.get("memory_delta_mb"); measured=bool(gfx or cpu or mem is not None); status="inconclusive"
 if measured: status="healthy"
 if any(g.get("janky_percentage",0)>b["janky_percentage_warning"] for g in gfx) or (mem is not None and mem>b["memory_growth_warning_mb"]) or metrics.get("health",{}).get("crashes",0) or metrics.get("health",{}).get("ans",0):status="warning"
 if not measured:status="unsupported"
 lines=["# Android performance session", "",f"**Status: {status}**", "", "## Device and Android environment",f"- Device: {manifest.get('device',{}).get('manufacturer')} {manifest.get('device',{}).get('model')} ({manifest.get('serial')})",f"- Android: {manifest.get('device',{}).get('android_release')} / API {manifest.get('device',{}).get('api_level')}",f"- Package: {manifest.get('package')} version {manifest.get('package_info',{}).get('version_name')}",f"- Duration: {manifest.get('duration_seconds')} seconds", "", "## Measurement coverage",f"- Coverage: `{json.dumps(metrics.get('coverage',{}),sort_keys=True)}`", "", "## Rendering",f"- Samples with frame data: {len(gfx)}",f"- Latest janky percentage: {gfx[-1].get('janky_percentage') if gfx else 'unavailable'}",f"- Latest p95 frame: {gfx[-1].get('p95_ms') if gfx else 'unavailable'} ms", "", "## CPU",f"- Per-sample process CPU: {cpu if cpu else 'unavailable'}%", "", "## Memory",f"- {metrics.get('memory_interpretation')}", "", "## Battery", "- Battery level, temperature and voltage are instantaneous device readings. App power attribution is unsupported.", "", "## Thermal", "- Thermal status comes from thermalservice when available; battery temperature does not prove CPU/GPU throttling.", "", "## Crashes and ANRs",f"- Crashes: {metrics.get('health',{}).get('crashes','unavailable')}; ANRs: {metrics.get('health',{}).get('ans','unavailable')}; restarts: {metrics.get('health',{}).get('restarts','unavailable')}", "", "## Idle behavior", "- Samples are correlated with the phase active at collection time; idle assessment requires an explicitly marked idle phase.", "", "## Warnings and limitations", "- gfxinfo reports rendering timing, not display presentation. OEM and Android version differences affect availability.", "- This report does not claim an overall PASS.", "", "## Raw evidence", "- [gfxinfo](raw/gfxinfo.txt)", "- [memory samples](raw/meminfo/)", "- [CPU samples](raw/cpu/)", "- [thermal samples](raw/thermal/)", "- [health logcat](raw/logcat/crash.txt)", "", "## Recommended next steps", "- Repeat on representative physical hardware and inspect Perfetto FrameTimeline when presentation timing matters.", "- Compare equivalent sessions and investigate sustained regressions with app-specific profiling.", ""]
 return "\n".join(lines)
def write_report(out,manifest,metrics):
 out=pathlib.Path(out); budgets_path=out/"budgets.json"; budgets=json.loads(budgets_path.read_text()) if budgets_path.exists() else None
 text=build_report(manifest,metrics,budgets);(out/"report.md").write_text(text,encoding="utf-8");return text
def compare(a,b):
 def read(path):return json.loads((pathlib.Path(path)/"metrics.json").read_text())
 x,y=read(a),read(b); keys=["memory_delta_mb"]
 av=x.get("memory_delta_mb");bv=y.get("memory_delta_mb"); results={}
 if av is not None and bv is not None:results["memory_delta_mb"]={"baseline":av,"candidate":bv,"absolute_delta":round(bv-av,3),"percent_delta":round(100*(bv-av)/abs(av),3) if av else None,"status":"measured"}
 else:results["memory_delta_mb"]={"baseline":av,"candidate":bv,"absolute_delta":None,"percent_delta":None,"status":"inconclusive"}
 for k in ("janky_percentage","p95_ms"):
  def latest(data):
   vals=[s.get("gfxinfo",{}).get(k) for s in data.get("samples",[]) if s.get("gfxinfo",{}).get("status")=="measured" and s.get("gfxinfo",{}).get(k) is not None]
   return vals[-1] if vals else None
  aa,bb=latest(x),latest(y);results[k]={"baseline":aa,"candidate":bb,"absolute_delta":round(bb-aa,3) if aa is not None and bb is not None else None,"percent_delta":round(100*(bb-aa)/abs(aa),3) if aa and bb is not None else None,"status":"measured" if aa is not None and bb is not None else "inconclusive"}
 result={"schema_version":1,"baseline":str(a),"candidate":str(b),"classification":"inconclusive" if any(v["status"]!="measured" for v in results.values()) else "regression" if any(v["absolute_delta"] is not None and v["absolute_delta"]>0 for k,v in results.items() if k in ("memory_delta_mb","janky_percentage","p95_ms")) else "healthy","deltas":results}
 target=pathlib.Path(b)/"comparisons";target.mkdir(parents=True,exist_ok=True)
 name=pathlib.Path(a).name+"-comparison.json";(target/name).write_text(json.dumps(result,indent=2),encoding="utf-8")
 return result
