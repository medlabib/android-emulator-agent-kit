import re
from .adb import AdbClient, AdbError, validate_serial

def _num(raw, pattern, cast=float):
 m=re.search(pattern,raw,re.I); return cast(m.group(1)) if m else None

def inspect_device(adb, serial):
 serial=validate_serial(serial); get=lambda prop:adb.device_run(serial,"shell","getprop",prop,timeout=10,check=False)
 props={k:get(k) for k in ("ro.build.version.release","ro.build.version.sdk","ro.product.manufacturer","ro.product.model","ro.build.fingerprint")}
 display=adb.device_run(serial,"shell","dumpsys","display",timeout=20,check=False)
 gfx=adb.device_run(serial,"shell","wm","size",timeout=10,check=False); dens=adb.device_run(serial,"shell","wm","density",timeout=10,check=False)
 mem=adb.device_run(serial,"shell","cat","/proc/meminfo",timeout=10,check=False); df=adb.device_run(serial,"shell","df","/data",timeout=10,check=False)
 renderer=adb.device_run(serial,"shell","dumpsys","SurfaceFlinger",timeout=10,check=False)
 battery=adb.device_run(serial,"shell","dumpsys","battery",timeout=10,check=False); thermal=adb.device_run(serial,"shell","dumpsys","thermalservice",timeout=10,check=False)
 return {"serial":serial,"android_release":props["ro.build.version.release"],"api_level":_num(props["ro.build.version.sdk"],r"(\d+)",int),"manufacturer":props["ro.product.manufacturer"],"model":props["ro.product.model"],"fingerprint":props["ro.build.fingerprint"],"resolution":re.search(r"Physical size:\s*(.*)",gfx).group(1) if re.search(r"Physical size:\s*(.*)",gfx) else None,"density":_num(dens,r"Physical density:\s*(\d+)",int),"refresh_hz":_num(display,r"(?:mRefreshRate|fps)=\s*([\d.]+)"),"memory_total_kb":_num(mem,r"MemTotal:\s*(\d+)",int),"storage_data":df,"gpu_renderer":renderer[:1000],"battery_capability":"available" if battery else "unavailable","thermal_capability":"available" if thermal else "unavailable","root":adb.device_run(serial,"shell","id",timeout=10,check=False).startswith("uid=0"),"dumpsys_commands":["gfxinfo","meminfo","cpuinfo","battery","batterystats","thermalservice","display"]}
