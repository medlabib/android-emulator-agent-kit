import csv, json, os, pathlib, statistics, time, uuid
from datetime import datetime, timezone
from .schema import SessionManifest
from .device import inspect_device
from .collectors.gfxinfo import parse_gfxinfo
from .collectors.meminfo import parse_meminfo
from .collectors.cpu import parse_cpuinfo, parse_loadavg, parse_status, parse_proc_stat
from .collectors.battery import parse_battery, parse_batterystats, parse_batterystats
from .collectors.thermal import parse_thermal
from .collectors.health import parse_health
PHASES=("baseline","startup","interaction","scrolling","idle","background","teardown")
DEFAULT_BUDGETS={"janky_percentage_warning":5.0,"memory_growth_warning_mb":50.0,"thermal_warning_status":3}
class ProfileSession:
 def __init__(self,adb,serial,package,output):
  self.adb=adb; self.serial=serial; self.package=package; self.out=pathlib.Path(output); self.started=time.time(); self.samples=[]; self.phases=[]
  for d in ("raw/meminfo","raw/cpu","raw/thermal","raw/batterystats","raw/logcat","raw","traces","comparisons"): (self.out/d).mkdir(parents=True,exist_ok=True)
  self.device=inspect_device(adb,serial)
  info=adb.device_run(serial,"shell","dumpsys","package",package,timeout=20,check=False)
  self.package_info={"version_name":self._find(info,r"versionName=([^\s]+)"),"version_code":self._find(info,r"versionCode=(\d+)")}
  self.manifest=SessionManifest(session_id=str(uuid.uuid4()),serial=serial,package=package,started_at=self._now(),device=self.device,package_info=self.package_info)
  self.mark("baseline")
 def _now(self):return datetime.now(timezone.utc).isoformat()
 def _find(self,s,p):
  import re
  m=re.search(p,s);return m.group(1) if m else None
 def mark(self,phase):
  if phase not in PHASES:raise ValueError(f"Invalid phase {phase!r}; expected one of {', '.join(PHASES)}")
  self.phases.append({"phase":phase,"timestamp":time.time()})
 def sample(self,index):
  t=time.time(); serial=self.serial; adb=self.adb
  def call(*args,timeout=20):return adb.device_run(serial,*args,timeout=timeout,check=False)
  gfx=call("shell","dumpsys","gfxinfo",self.package,"framestats"); mem=call("shell","dumpsys","meminfo",self.package); cpu=call("shell","dumpsys","cpuinfo"); battery=call("shell","dumpsys","battery"); thermal=call("shell","dumpsys","thermalservice"); proc=call("shell","pidof",self.package).split(); pid=proc[0] if proc else ""
  self._write("raw/gfxinfo.txt",gfx);self._write(f"raw/meminfo/{index}.txt",mem); self._write(f"raw/cpu/{index}.txt",cpu); self._write(f"raw/thermal/{index}.txt",thermal)
  stat=call("shell",f"cat /proc/{pid}/stat") if pid else ""; status=call("shell",f"cat /proc/{pid}/status") if pid else ""
  proc_values=parse_proc_stat(stat)
  previous=self.samples[-1].get("proc_stat",{}) if self.samples else {}
  proc_values["cpu_ticks_delta"]=(proc_values["utime_ticks"]+proc_values["stime_ticks"]-previous.get("utime_ticks",0)-previous.get("stime_ticks",0)) if proc_values.get("status")=="measured" and previous.get("status")=="measured" else None
  sample={"timestamp":t,"phase":self.current_phase(t),"meminfo":parse_meminfo(mem),"cpu":parse_cpuinfo(cpu,self.package),"load":parse_loadavg(call("shell","cat /proc/loadavg")),"threads":parse_status(status),"proc_stat":proc_values,"battery":parse_battery(battery),"thermal":parse_thermal(thermal),"gfxinfo":parse_gfxinfo(gfx,self.device.get("refresh_hz"))}
  self.samples.append(sample);return sample
 def current_phase(self,t):return next((p["phase"] for p in reversed(self.phases) if p["timestamp"]<=t),"baseline")
 def _write(self,path,value): (self.out/path).write_text(value,encoding="utf-8")
 def finish(self):
  crash=self.adb.device_run(self.serial,"logcat","-d","-b","crash","-t","500",timeout=20,check=False)
  main=self.adb.device_run(self.serial,"logcat","-d","-t","500",timeout=20,check=False)
  self._write("raw/logcat/crash.txt",crash+"\n"+main)
  bat=self.adb.device_run(self.serial,"shell","dumpsys","batterystats",timeout=30,check=False)
  self._write("raw/batterystats/battery.txt",self.adb.device_run(self.serial,"shell","dumpsys","battery",timeout=15,check=False));self._write("raw/batterystats/batterystats.txt",bat)
  mem=[s["meminfo"].get("total_pss_mb") for s in self.samples]; mem=[x for x in mem if x is not None]
  baseline=mem[0] if mem else None; last=mem[-1] if mem else None
  delta=round(last-baseline,3) if baseline is not None and last is not None else None
  phase_summaries={}
  for phase in {s["phase"] for s in self.samples}:
   group=[s for s in self.samples if s["phase"]==phase]
   cp=[s["cpu"].get("process_cpu_percent") for s in group if s["cpu"].get("process_cpu_percent") is not None]
   mp=[s["meminfo"].get("total_pss_mb") for s in group if s["meminfo"].get("total_pss_mb") is not None]
   phase_summaries[phase]={"sample_count":len(group),"cpu_mean_percent":round(sum(cp)/len(cp),3) if cp else None,"memory_mean_mb":round(sum(mp)/len(mp),3) if mp else None,"status":"measured" if cp or mp else "unavailable"}
  gvals=[s["gfxinfo"] for s in self.samples if s["gfxinfo"].get("status")=="measured"]
  records={}
  for name,value,unit,present,source,limit in [
   ("memory_delta",delta,"MB",delta is not None,"dumpsys meminfo last minus first","Android memory accounting varies by version/OEM"),
   ("frame_jank_percentage",gvals[-1].get("janky_percentage") if gvals else None,"%",bool(gvals),"dumpsys gfxinfo framestats","Rendering completion is not display presentation"),
   ("frame_p95",gvals[-1].get("p95_ms") if gvals else None,"ms",bool(gvals),"dumpsys gfxinfo framestats","Refresh rate fallback and presentation limitations apply"),
   ("process_cpu_last",self.samples[-1]["cpu"].get("process_cpu_percent") if self.samples else None,"%",bool(self.samples and self.samples[-1]["cpu"].get("status")=="measured"),"dumpsys cpuinfo sample","Per-sample snapshot, not sustained usage")]:
   records[name]={"value":value,"unit":unit,"status":"measured" if present else "unavailable","confidence":"medium" if present else "low","limitations":limit,"source":source,"timestamp":self.samples[-1]["timestamp"] if self.samples else None}
  metrics={"schema_version":1,"metric_records":records,"phase_summaries":phase_summaries,"samples":self.samples,"memory_delta_mb":delta,"memory_interpretation":("Memory increased by %.3f MB; possible memory retention; further investigation recommended."%delta if delta and delta>0 else "Memory remained elevated or stable during this observation." if delta is not None else "Memory change unavailable."),"health":parse_health(crash,main),"battery_stats":parse_batterystats(bat),"coverage":{"gfxinfo":"measured" if any(s["gfxinfo"]["total_frames"] for s in self.samples) else "unavailable","cpu":"measured" if any(s["cpu"]["status"]=="measured" for s in self.samples) else "unavailable","memory":"measured" if mem else "unavailable"}}
  self.manifest.ended_at=self._now();self.manifest.duration_seconds=round(time.time()-self.started,3);self.manifest.phases=self.phases;self.manifest.metrics=metrics
  self._write("manifest.json",json.dumps(self.manifest.to_dict(),indent=2));self._write("metrics.json",json.dumps(metrics,indent=2))
  self._timeline();from .report import write_report;write_report(self.out,self.manifest.to_dict(),metrics)
  return metrics
 def _timeline(self):
  with (self.out/"timeline.csv").open("w",newline="",encoding="utf-8") as f:
   w=csv.writer(f);w.writerow(["timestamp","phase","cpu_percent","total_pss_mb","threads","thermal_status"])
   for s in self.samples:w.writerow([s["timestamp"],s["phase"],s["cpu"].get("process_cpu_percent"),s["meminfo"].get("total_pss_mb"),s["threads"].get("threads"),s["thermal"].get("status_name")])
