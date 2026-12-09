"""Optional bounded Perfetto capture. Unsupported cleanly when unavailable."""
CONFIG='''buffers: { size_kb: 8192 fill_policy: RING_BUFFER }\ndata_sources: { config { name: "linux.ftrace" ftrace_config { ftrace_events: "sched/sched_switch" ftrace_events: "power/cpu_frequency" ftrace_events: "power/cpu_idle" } } }\ndata_sources: { config { name: "android.surfaceflinger.frametimeline" } }\nduration_ms: 120000\n'''
def capture(adb, serial, output, duration):
 duration=min(120,max(1,int(duration)))
 check=adb.device_run(serial,"shell","perfetto","--version",timeout=10,check=False)
 if not check:return {"status":"unsupported","limitations":"perfetto executable unavailable"}
 # Config is generated locally and passed as a bounded command payload.
 config=CONFIG.replace("duration_ms: 120000",f"duration_ms: {duration*1000}")
 try:
  adb.device_run(serial,"shell","perfetto","-c",config,"-o","/data/misc/perfetto-traces/android-lab.perfetto-trace",timeout=duration+20)
  adb.run(["-s",serial,"pull","/data/misc/perfetto-traces/android-lab.perfetto-trace",str(output)],timeout=30)
  return {"status":"measured","limitations":"Trace sources depend on Android build support."}
 except Exception as e:return {"status":"unsupported","limitations":str(e)}
