import re
FIELDS={"total_pss_kb":r"Total\s+PSS:\s*([\d,]+)","java_heap_kb":r"Java Heap:\s*([\d,]+)","native_heap_kb":r"Native Heap:\s*([\d,]+)","graphics_kb":r"Graphics:\s*([\d,]+)","private_dirty_kb":r"Private Dirty:\s*([\d,]+)","shared_dirty_kb":r"Shared Dirty:\s*([\d,]+)","swap_pss_kb":r"SwapPss:\s*([\d,]+)","total_kb":r"TOTAL\s+([\d,]+)"}
def parse_meminfo(raw):
 out={}
 for key,pat in FIELDS.items():
  m=re.search(pat,raw,re.I)
  out[key.replace("_kb","_mb")]=round(int(m.group(1).replace(",",""))/1024,3) if m else None
 out.update(status="measured" if any(v is not None for v in out.values()) else "unavailable",unit="MB",confidence="high",limitations="Android dumpsys meminfo accounting varies by version and OEM.")
 return out
