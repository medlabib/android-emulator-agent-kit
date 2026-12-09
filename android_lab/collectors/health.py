import re
PATTERNS={"crashes":r"FATAL EXCEPTION","ans":r"ANR in ","restarts":r"Process .* died|lowmemorykiller"}
def parse_health(crash, main):
 raw=crash+"\n"+main
 anrs=len(re.findall(PATTERNS["ans"],raw,re.I))
 return {"crashes":len(re.findall(PATTERNS["crashes"],raw,re.I)),"ans":anrs,"anrs":anrs,"restarts":len(re.findall(PATTERNS["restarts"],raw,re.I)),"status":"measured","limitations":"Bounded logcat scan; events outside retained buffers may be missed."}
