"""Optional bounded Perfetto capture using an on-device text config file."""
import pathlib, tempfile

CONFIG='''buffers: { size_kb: 8192 fill_policy: RING_BUFFER }
data_sources: { config { name: "linux.ftrace" ftrace_config { ftrace_events: "sched/sched_switch" ftrace_events: "power/cpu_frequency" ftrace_events: "power/cpu_idle" } } }
data_sources: { config { name: "android.surfaceflinger.frametimeline" } }
duration_ms: {duration}
'''
def capture(adb,serial,output,duration):
 duration=min(120,max(1,int(duration))); probe=adb.device_run(serial,"shell","perfetto","--version",timeout=10,check=False)
 if not probe: return {"status":"unsupported","reason":"perfetto executable unavailable"}
 output=pathlib.Path(output); output.parent.mkdir(parents=True,exist_ok=True); remote_cfg="/data/local/tmp/android-lab-perfetto.cfg"; remote_trace="/data/local/tmp/android-lab-perfetto.trace"
 try:
  with tempfile.NamedTemporaryFile("w",encoding="utf-8",suffix=".cfg") as f:
   f.write(CONFIG.format(duration=duration*1000)); f.flush(); adb.device_run(serial,"push",f.name,remote_cfg,timeout=20)
  adb.device_run(serial,"shell","perfetto","--txt","-c",remote_cfg,"-o",remote_trace,timeout=duration+20)
  adb.device_run(serial,"pull",remote_trace,str(output),timeout=30)
  return {"status":"measured","path":str(output),"duration_seconds":duration,"limitations":"Configured sources were accepted by this device; trace interpretation remains build dependent."}
 except Exception as e: return {"status":"unsupported","reason":str(e)}
