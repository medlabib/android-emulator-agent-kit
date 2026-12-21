import argparse, json, pathlib, sys, time, select
from .adb import AdbClient, AdbError, validate_package
from .device import inspect_device
from .session import ProfileSession, PHASES
from .report import compare, write_report

def _json(value): print(json.dumps(value,indent=2,ensure_ascii=False))
def _error(e,as_json=False):
 result={"ok":False,"error":str(e)}
 if as_json:_json(result)
 else:print(f"ERROR: {e}",file=sys.stderr)
 return 2

def main(argv=None):
 p=argparse.ArgumentParser(prog="android-lab",description="Local-first Android performance observability")
 s=p.add_subparsers(dest="command",required=True)
 q=s.add_parser("devices");q.add_argument("--json",action="store_true")
 q=s.add_parser("inspect");q.add_argument("--serial",required=True);q.add_argument("--json",action="store_true")
 q=s.add_parser("profile");sub=q.add_subparsers(dest="action")
 q.add_argument("--serial");q.add_argument("--package");q.add_argument("--duration",type=int,default=120);q.add_argument("--sample-interval",type=float,default=1);q.add_argument("--idle-observation",type=int,default=30);q.add_argument("--output",default="artifacts/performance");q.add_argument("--no-journey",action="store_true");q.add_argument("--perfetto",action="store_true")
 for act in ("status","stop"):
  z=sub.add_parser(act);z.add_argument("--output",required=True);z.add_argument("--json",action="store_true")
 z=sub.add_parser("mark");z.add_argument("phase",choices=PHASES);z.add_argument("--output",required=True);z.add_argument("--json",action="store_true")
 q=s.add_parser("report");q.add_argument("dir");q.add_argument("--json",action="store_true")
 q=s.add_parser("compare");q.add_argument("baseline");q.add_argument("candidate");q.add_argument("--json",action="store_true")
 a=p.parse_args(argv); adb=AdbClient()
 try:
  if a.command=="devices":
   ds=adb.devices(); _json({"devices":ds}) if a.json else print("\n".join(f"{d['serial']}\t{d['state']}" for d in ds));return 0
  if a.command=="inspect":
   result=inspect_device(adb,a.serial);_json(result) if a.json else print(json.dumps(result,indent=2));return 0
  if a.command=="profile" and a.action:
   out=pathlib.Path(a.output);control=out/"control.json"
   if a.action=="stop":
    out.mkdir(parents=True,exist_ok=True);tmp=control.with_suffix(".tmp");tmp.write_text(json.dumps({"stop":True}));tmp.replace(control);res={"ok":True,"stop_requested":True,"output":str(out)}
   elif a.action=="mark":
    marks=out/"phases.json";out.mkdir(parents=True,exist_ok=True);data=json.loads(marks.read_text()) if marks.exists() else [];data.append({"phase":a.phase,"timestamp":time.time()});marks.write_text(json.dumps(data));res={"ok":True,"phase":a.phase}
   else:res={"ok":True,"exists":out.exists(),"control":json.loads(control.read_text()) if control.exists() else {"stop":False},"manifest":str(out/"manifest.json")}
   _json(res) if a.json else print(json.dumps(res,indent=2));return 0
  if a.command=="profile":
   if not a.serial or not a.package:raise ValueError("profile run requires --serial and --package")
   if a.duration<1 or a.sample_interval<=0 or a.idle_observation<0:raise ValueError("duration and sample interval must be positive; idle observation cannot be negative")
   validate_package(a.package);serial=adb.resolve_serial(a.serial);session=ProfileSession(adb,serial,a.package,a.output)
   control=pathlib.Path(a.output)/"control.json";phasefile=pathlib.Path(a.output)/"phases.json"
   session.sample(0); session.mark("startup"); deadline=time.monotonic()+a.duration; i=1
   while time.monotonic()<deadline:
    if sys.stdin.isatty() and select.select([sys.stdin],[],[],0)[0] and sys.stdin.read(1)=="":break
    if control.exists() and json.loads(control.read_text()).get("stop"):break
    if phasefile.exists():
     for mark in json.loads(phasefile.read_text()):
      if mark not in session.phases:
       session.phases.append(mark)
       if mark.get("phase") not in ("baseline","idle"): session.checkpoint(mark.get("phase"))
    session.sample(i);i+=1;time.sleep(min(a.sample_interval,max(0,deadline-time.monotonic())))
   if a.idle_observation>0:
    session.checkpoint("during-workflow"); session.mark("idle"); idle_deadline=time.monotonic()+a.idle_observation; session.checkpoint("idle")
    while time.monotonic()<idle_deadline:
     session.sample(i);i+=1;time.sleep(min(a.sample_interval,max(0,idle_deadline-time.monotonic())))
   metrics=session.finish()
   if a.perfetto:
    from .collectors.perfetto import capture
    metrics["perfetto"]=capture(adb,serial,pathlib.Path(a.output)/"traces/session.perfetto-trace",min(a.duration,120))
    manifest_path=pathlib.Path(a.output)/"manifest.json"
    manifest=json.loads(manifest_path.read_text());manifest["metrics"]["perfetto"]=metrics["perfetto"]
    manifest_path.write_text(json.dumps(manifest,indent=2));(pathlib.Path(a.output)/"metrics.json").write_text(json.dumps(metrics,indent=2))
    write_report(pathlib.Path(a.output),manifest,metrics)
   return 0
  if a.command=="report":
   out=pathlib.Path(a.dir);manifest=json.loads((out/"manifest.json").read_text());metrics=json.loads((out/"metrics.json").read_text());text=write_report(out,manifest,metrics)
   if a.json:_json({"status":next((x.split(": ",1)[1].rstrip("**") for x in text.splitlines() if x.startswith("**Status:")),"inconclusive"),"report":text})
   else:print(text);return 0
  if a.command=="compare":res=compare(a.baseline,a.candidate);_json(res) if a.json else print(json.dumps(res,indent=2));return 0
 except Exception as e:return _error(e,getattr(a,"json",False))
 return 0
if __name__=="__main__":raise SystemExit(main())
