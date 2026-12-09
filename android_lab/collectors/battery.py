import re

def parse_battery(raw):
 result={}
 for key,pat,conv in [("level",r"level:\s*(\d+)",int),("temperature_c",r"temperature:\s*(-?\d+)",lambda x:int(x)/10),("voltage_mv",r"voltage:\s*(\d+)",int),("status_code",r"status:\s*(\d+)",int)]:
  m=re.search(pat,raw,re.I)
  if m:result[key]=conv(m.group(1))
 result["status"]="measured" if result else "unavailable"; result["power_attribution"]={"status":"unsupported","limitations":"Instantaneous app power attribution is unavailable; no watt estimate is made."}
 return result
def parse_batterystats(raw):
 wake=re.findall(r"Wake lock\s+([^\n:]+)",raw,re.I); cpu=re.findall(r"uid\s+(\d+).*?cpu(?: time)?\s*[:=]\s*([\d.]+)\s*(ms|s)?",raw,re.I)
 return {"wake_locks":wake,"uid_cpu_time":[{"uid":int(u),"value":float(v),"unit":unit or "ms"} for u,v,unit in cpu],"status":"measured" if wake or cpu else "unavailable"}
