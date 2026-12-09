import re

def parse_cpuinfo(raw, package):
 for line in raw.splitlines():
  if package in line:
   m=re.search(r"([\d.]+)%.*?"+re.escape(package),line)
   if m:return {"process_cpu_percent":float(m.group(1)),"status":"measured","source":"dumpsys cpuinfo","confidence":"medium"}
 return {"process_cpu_percent":None,"status":"unavailable","source":"dumpsys cpuinfo","confidence":"low"}
def parse_top(raw, package):
 for line in raw.splitlines():
  if package in line:
   m=re.search(r"(?:^|\s)([\d.]+)%",line)
   if m:return {"process_cpu_percent":float(m.group(1)),"status":"measured","source":"top","confidence":"medium"}
 return {"process_cpu_percent":None,"status":"unavailable","source":"top","confidence":"low"}
def parse_proc_stat(raw):
 try:
  tail=raw[raw.rfind(")")+2:].split(); return {"utime_ticks":int(tail[11]),"stime_ticks":int(tail[12]),"status":"measured"}
 except (ValueError,IndexError):return {"utime_ticks":None,"stime_ticks":None,"status":"unavailable"}
def parse_status(raw):
 m=re.search(r"^Threads:\s*(\d+)",raw,re.M); return {"threads":int(m.group(1)) if m else None,"status":"measured" if m else "unavailable"}
def parse_loadavg(raw):
 vals=raw.split()[:3]
 try:return {"load_1m":float(vals[0]),"load_5m":float(vals[1]),"load_15m":float(vals[2]),"status":"measured"}
 except (ValueError,IndexError):return {"load_1m":None,"load_5m":None,"load_15m":None,"status":"unavailable"}
