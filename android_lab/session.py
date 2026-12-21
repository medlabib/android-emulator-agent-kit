"""Bounded performance session collection."""
import csv, json, pathlib, time, uuid
from datetime import datetime, timezone
from .schema import SessionManifest
from .device import inspect_device
from .collectors.gfxinfo import parse_gfxinfo
from .collectors.meminfo import parse_meminfo
from .collectors.cpu import parse_cpuinfo, parse_loadavg, parse_status, parse_proc_stat
from .collectors.battery import parse_battery, parse_batterystats
from .collectors.thermal import parse_thermal
from .collectors.health import parse_health

PHASES=("baseline","startup","interaction","scrolling","idle","background","teardown")
DEFAULT_BUDGETS={"janky_percentage_warning":5.0,"memory_growth_warning_mb":50.0,"thermal_warning_status":3,"cpu_warning_percent":80.0}
def memory_interpretation(delta):
 if delta is None:return "Memory change unavailable."
 if delta>0:return "Memory increased by %.3f MB; possible retention, requiring investigation."%delta
 if delta<0:return "Memory decreased by %.3f MB during observation."%abs(delta)
 return "Memory was unchanged during observation."

class ProfileSession:
 def __init__(self,adb,serial,package,output):
  self.adb=adb; self.serial=serial; self.package=package; self.out=pathlib.Path(output); self.started=time.time(); self.samples=[]; self.phases=[]; self.gfx_checkpoints=[]
  for d in ("raw/meminfo","raw/cpu","raw/thermal","raw/battery","raw/logcat","raw/gfxinfo","traces","comparisons"): (self.out/d).mkdir(parents=True,exist_ok=True)
  self.device=inspect_device(adb,serial)
  info=adb.device_run(serial,"shell","dumpsys","package",package,timeout=20,check=False)
  import re
  self.package_info={"version_name":(re.search(r"versionName=([^\s]+)",info) or [None,None])[1],"version_code":(re.search(r"versionCode=(\d+)",info) or [None,None])[1]}
  self.manifest=SessionManifest(session_id=str(uuid.uuid4()),serial=serial,package=package,started_at=self._now(),device=self.device,package_info=self.package_info)
  self.mark("baseline"); self.checkpoint("baseline")
 def _now(self): return datetime.now(timezone.utc).isoformat()
 def mark(self,phase):
  if phase not in PHASES: raise ValueError(f"Invalid phase {phase!r}; expected one of {', '.join(PHASES)}")
  self.phases.append({"phase":phase,"timestamp":time.time()})
 def current_phase(self,t): return next((p["phase"] for p in reversed(self.phases) if p["timestamp"]<=t),"baseline")
 def _write(self,path,value):
  target=self.out/path; target.parent.mkdir(parents=True,exist_ok=True); target.write_text(value,encoding="utf-8")
 def _call(self,*args,timeout=20): return self.adb.device_run(self.serial,*args,timeout=timeout,check=False)
 def checkpoint(self,phase=None):
  phase=phase or self.current_phase(time.time()); stamp=len(self.gfx_checkpoints)
  raw=self._call("shell","dumpsys","gfxinfo",self.package,"framestats")
  name=f"raw/gfxinfo/{stamp:03d}-{phase}.txt"; self._write(name,raw)
  result=parse_gfxinfo(raw,self.device.get("refresh_hz")); entry={"phase":phase,"timestamp":time.time(),"path":name,"gfxinfo":result}; self.gfx_checkpoints.append(entry)
  if self.samples: self.samples[-1]["gfxinfo_checkpoint"]=result
  return entry
 def sample(self,index):
  t=time.time(); mem=self._call("shell","dumpsys","meminfo",self.package); cpu=self._call("shell","dumpsys","cpuinfo"); thermal=self._call("shell","dumpsys","thermalservice"); battery=self._call("shell","dumpsys","battery")
  self._write(f"raw/meminfo/{index:04d}.txt",mem); self._write(f"raw/cpu/{index:04d}.txt",cpu); self._write(f"raw/thermal/{index:04d}.txt",thermal); self._write(f"raw/battery/{index:04d}.txt",battery)
  pids=self._call("shell","pidof",self.package).split(); pid=pids[0] if pids else ""
  stat=self._call("shell",f"cat /proc/{pid}/stat") if pid else ""; status=self._call("shell",f"cat /proc/{pid}/status") if pid else ""
  proc=parse_proc_stat(stat); prev=self.samples[-1].get("proc_stat",{}) if self.samples else {}
  proc["cpu_ticks_delta"]=(proc["utime_ticks"]+proc["stime_ticks"]-prev.get("utime_ticks",0)-prev.get("stime_ticks",0)) if proc.get("status")=="measured" and prev.get("status")=="measured" else None
  row={"timestamp":t,"phase":self.current_phase(t),"meminfo":parse_meminfo(mem),"cpu":parse_cpuinfo(cpu,self.package),"load":parse_loadavg(self._call("shell","cat /proc/loadavg")),"threads":parse_status(status),"proc_stat":proc,"battery":parse_battery(battery),"thermal":parse_thermal(thermal),"gfxinfo_checkpoint":None}
  self.samples.append(row); return row
 def finish(self):
  self.checkpoint(self.current_phase(time.time()))
  crash=self._call("logcat","-d","-b","crash","-t","500"); main=self._call("logcat","-d","-t","500"); self._write("raw/logcat/crash.txt",crash+"\n"+main)
  bat=self._call("shell","dumpsys","batterystats",timeout=30); self._write("raw/batterystats.txt",bat)
  mem=[s["meminfo"].get("total_pss_mb") for s in self.samples]; mem=[v for v in mem if v is not None]; baseline=mem[0] if mem else None; last=mem[-1] if mem else None; delta=round(last-baseline,3) if baseline is not None and last is not None else None
  summaries={}
  for phase in ("baseline","startup","interaction","scrolling","idle","background","teardown"):
   group=[s for s in self.samples if s["phase"]==phase]; cp=[s["cpu"].get("process_cpu_percent") for s in group if s["cpu"].get("process_cpu_percent") is not None]; mp=[s["meminfo"].get("total_pss_mb") for s in group if s["meminfo"].get("total_pss_mb") is not None]
   summaries[phase]={"sample_count":len(group),"cpu_mean_percent":round(sum(cp)/len(cp),3) if cp else None,"memory_mean_mb":round(sum(mp)/len(mp),3) if mp else None,"status":"measured" if cp or mp else "unavailable"}
  workflow=[s for s in self.samples if s["phase"] not in ("baseline","idle")]; cp=[s["cpu"].get("process_cpu_percent") for s in workflow if s["cpu"].get("process_cpu_percent") is not None]; mp=[s["meminfo"].get("total_pss_mb") for s in workflow if s["meminfo"].get("total_pss_mb") is not None]
  summaries["during-workflow"]={"sample_count":len(workflow),"cpu_mean_percent":round(sum(cp)/len(cp),3) if cp else None,"memory_mean_mb":round(sum(mp)/len(mp),3) if mp else None,"status":"measured" if cp or mp else "unavailable"}
  gfx=[x["gfxinfo"] for x in self.gfx_checkpoints if x["gfxinfo"].get("status")=="measured"]; latest=gfx[-1] if gfx else {}; health=parse_health(crash,main); battery=next((s["battery"] for s in reversed(self.samples) if s["battery"].get("level") is not None),{}); thermal=next((s["thermal"] for s in reversed(self.samples) if s["thermal"].get("status_code") is not None),{})
  cpuvals=[s["cpu"].get("process_cpu_percent") for s in self.samples if s["cpu"].get("process_cpu_percent") is not None]; cpu_last=cpuvals[-1] if cpuvals else None
  records={}
  def record(k,v,u,src,status=None,limitations="Android version and OEM output can affect availability.",confidence=None):
   ok=v is not None; records[k]={"metric":k,"value":v,"unit":u,"source":src,"timestamp":self._now(),"status":status or ("measured" if ok else "unavailable"),"confidence":confidence or ("medium" if ok else "low"),"limitations":limitations}
  for k in ("total_frames","janky_frames","janky_percentage","p50_ms","p90_ms","p95_ms","p99_ms","frames_over_16_67_ms","frames_over_33_33_ms","frames_over_refresh_budget","longest_frame_ms"): record(k,latest.get(k),"%" if k=="janky_percentage" else "ms" if k.endswith("_ms") or k=="longest_frame_ms" else "frames","dumpsys gfxinfo framestats",limitations=latest.get("limitations","No valid gfxinfo checkpoint."))
  record("process_cpu_latest",cpu_last,"%","dumpsys cpuinfo"); record("process_cpu_mean",round(sum(cpuvals)/len(cpuvals),3) if cpuvals else None,"%","dumpsys cpuinfo samples")
  record("memory_total_pss_latest",last,"MB","dumpsys meminfo Total PSS"); record("memory_total_pss_delta",delta,"MB","last minus baseline Total PSS")
  record("thermal_status",thermal.get("status_name"),"status","dumpsys thermalservice",limitations=thermal.get("limitations","Thermal status unavailable."))
  record("battery_level",battery.get("level"),"%","dumpsys battery"); record("battery_temperature",battery.get("temperature_c"),"C","dumpsys battery")
  for key in ("crashes","anrs","restarts"): record(key,health.get(key),"events","bounded logcat",limitations=health["limitations"])
  metrics={"schema_version":1,"metric_records":records,"phase_summaries":summaries,"samples":self.samples,"gfxinfo_checkpoints":self.gfx_checkpoints,"memory_delta_mb":delta,"memory_interpretation":memory_interpretation(delta),"health":health,"battery_stats":parse_batterystats(bat),"coverage":{"gfxinfo":"measured" if gfx else "unavailable","cpu":"measured" if cpuvals else "unavailable","memory":"measured" if mem else "unavailable"}}
  self.manifest.ended_at=self._now(); self.manifest.duration_seconds=round(time.time()-self.started,3); self.manifest.phases=self.phases; self.manifest.metrics=metrics
  self._write("manifest.json",json.dumps(self.manifest.to_dict(),indent=2)); self._write("metrics.json",json.dumps(metrics,indent=2)); self._timeline()
  from .report import write_report; write_report(self.out,self.manifest.to_dict(),metrics); return metrics
 def _timeline(self):
  with (self.out/"timeline.csv").open("w",newline="",encoding="utf-8") as f:
   w=csv.writer(f); w.writerow(["timestamp","phase","cpu_percent","total_pss_mb","threads","thermal_status"])
   for s in self.samples: w.writerow([s["timestamp"],s["phase"],s["cpu"].get("process_cpu_percent"),s["meminfo"].get("total_pss_mb"),s["threads"].get("threads"),s["thermal"].get("status_name")])
