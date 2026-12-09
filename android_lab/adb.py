"""Safe, explicit-target ADB invocation."""
import os, re, shutil, subprocess

PACKAGE_RE = re.compile(r"^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+$")
SERIAL_RE = re.compile(r"^[A-Za-z0-9._:-]+$")

def validate_package(value):
    if not isinstance(value, str) or not PACKAGE_RE.fullmatch(value): raise ValueError(f"Invalid Android package ID: {value!r}")
    return value

def validate_serial(value):
    if not isinstance(value, str) or not value.strip() or not SERIAL_RE.fullmatch(value): raise ValueError(f"Invalid device serial: {value!r}")
    return value.strip()

class AdbError(RuntimeError): pass
class AdbClient:
    def __init__(self, executable=None): self.executable = executable or os.getenv("ANDROID_ADB", "adb")
    def run(self, argv, timeout=30, check=True):
        if timeout <= 0: raise ValueError("timeout must be positive")
        cmd = [self.executable, *map(str, argv)]
        try: p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        except FileNotFoundError as e: raise AdbError(f"Command not found: {self.executable}") from e
        except subprocess.TimeoutExpired as e: raise AdbError(f"ADB command timed out after {timeout}s") from e
        if check and p.returncode: raise AdbError(f"ADB command failed ({p.returncode}): {p.stderr.strip() or p.stdout.strip()}")
        return p.stdout.strip()
    def device_run(self, serial, *argv, timeout=30, check=True):
        serial = validate_serial(serial)
        return self.run(["-s", serial, *argv], timeout=timeout, check=check)
    def shell(self, serial, command, timeout=30, check=True):
        if not isinstance(command, str) or not command or "\x00" in command: raise ValueError("invalid shell command")
        return self.device_run(serial, "shell", command, timeout=timeout, check=check)
    def devices(self):
        raw = self.run(["devices", "-l"], timeout=10, check=False)
        rows=[]
        for line in raw.splitlines()[1:]:
            cols=line.split()
            if cols: rows.append({"serial":cols[0],"state":cols[1] if len(cols)>1 else "unknown","details":cols[2:]})
        return rows
    def resolve_serial(self, serial=None):
        found=self.devices()
        ready=[d["serial"] for d in found if d["state"]=="device"]
        if serial: return validate_serial(serial)
        if len(ready)==1: return ready[0]
        if not ready: raise AdbError(f"No ready devices found; devices: {found}")
        raise AdbError(f"Multiple devices found; specify --serial. devices: {found}")
