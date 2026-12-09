import re
THERMAL={0:"none",1:"light",2:"moderate",3:"severe",4:"critical",5:"emergency",6:"shutdown"}
def parse_thermal(raw):
 m=re.search(r"(?:mCurrentThermalStatus|Current thermal status|Thermal Status|status)\s*[:=]\s*(\d+)",raw,re.I)
 status=int(m.group(1)) if m else None
 temps=[]
 for line in raw.splitlines():
  t=re.search(r"([\w.-]*(?:temp|temperature)[\w.-]*)\s*[:=]\s*(-?\d+(?:\.\d+)?)\s*(?:°?C)?",line,re.I)
  if t:temps.append({"name":t.group(1),"value":float(t.group(2))})
 return {"status_code":status,"status_name":THERMAL.get(status),"temperatures":temps,"status":"measured" if status is not None or temps else "unavailable","limitations":"Thermal status is device reported; battery temperature alone does not establish CPU/GPU throttling."}
