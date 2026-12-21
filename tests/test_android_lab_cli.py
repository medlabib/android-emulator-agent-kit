import os, pathlib, subprocess, sys, tempfile, unittest

class FakeAdbCliTests(unittest.TestCase):
 def test_profile_control_commands(self):
  from android_lab.cli import main
  with tempfile.TemporaryDirectory() as tmp:
   self.assertEqual(main(['profile','status','--output',tmp,'--json']),0)
   self.assertEqual(main(['profile','mark','idle','--output',tmp,'--json']),0)
   self.assertEqual(main(['profile','stop','--output',tmp,'--json']),0)
   self.assertTrue((pathlib.Path(tmp)/'control.json').exists());self.assertTrue((pathlib.Path(tmp)/'phases.json').exists())
 def test_profile_control_commands(self):
  from android_lab.cli import main
  with tempfile.TemporaryDirectory() as tmp:
   self.assertEqual(main(['profile','status','--output',tmp,'--json']),0)
   self.assertEqual(main(['profile','mark','idle','--output',tmp,'--json']),0)
   self.assertEqual(main(['profile','stop','--output',tmp,'--json']),0)
   self.assertTrue((pathlib.Path(tmp)/'control.json').exists());self.assertTrue((pathlib.Path(tmp)/'phases.json').exists())
 def test_cli_devices_inspect_profile_report_compare(self):
  repo=pathlib.Path(__file__).resolve().parents[1];fixtures=pathlib.Path(__file__).parent/'fixtures'
  with tempfile.TemporaryDirectory() as tmp:
   bindir=pathlib.Path(tmp)/'bin';bindir.mkdir();exe=bindir/'adb'
   exe.write_text('''#!/usr/bin/env python3
import pathlib,sys
args=sys.argv[1:]
if args[:1]==["devices"]: print("List of devices attached\\nfixture-1 device model:Pixel_8");raise SystemExit
if args[:2]==["-s","fixture-1"]: args=args[2:]
s=" ".join(args); f=pathlib.Path(%r)
if "getprop ro.build.version.release" in s: print("14")
elif "getprop ro.build.version.sdk" in s: print("34")
elif "getprop ro.product.manufacturer" in s: print("Google")
elif "getprop ro.product.model" in s: print("Pixel_8")
elif "getprop ro.build.fingerprint" in s: print("google/pixel")
elif "dumpsys display" in s: print("mRefreshRate=120.0")
elif "wm size" in s: print("Physical size: 1080x2400")
elif "wm density" in s: print("Physical density: 420")
elif "cat /proc/meminfo" in s: print("MemTotal: 8000000 kB")
elif "df /data" in s: print("/data 100 20 80")
elif "SurfaceFlinger" in s: print("GLES renderer: fixture")
elif "dumpsys battery" in s: print((f/"battery.txt").read_text())
elif "thermalservice" in s: print((f/"thermalservice.txt").read_text())
elif "shell id" in s: print("uid=2000(shell)")
elif "dumpsys package" in s: print("versionName=1.2 versionCode=12")
elif "dumpsys gfxinfo" in s: print((f/"gfxinfo_framestats.txt").read_text())
elif "dumpsys meminfo" in s: print((f/"meminfo.txt").read_text())
elif "dumpsys cpuinfo" in s: print((f/"cpuinfo.txt").read_text())
elif "pidof" in s: print("1234")
elif "/proc/1234/stat" in s: print("1234 (app) S 0 0 0 0 0 0 0 0 0 0 12 5")
elif "/proc/1234/status" in s: print("Threads: 10")
elif "/proc/loadavg" in s: print("0.10 0.20 0.30 1/100 1")
elif "logcat" in s: print((f/"logcat.txt").read_text())
elif "batterystats" in s: print("Wake lock fixture")
''' % str(fixtures),encoding='utf-8');exe.chmod(0o755)
   env={**os.environ,'PATH':str(bindir)+os.pathsep+os.environ.get('PATH','')}
   def call(*args): return subprocess.run([sys.executable,'-m','android_lab',*args],cwd=repo,env=env,text=True,capture_output=True,timeout=20)
   self.assertEqual(call('devices','--json').returncode,0)
   self.assertEqual(call('inspect','--serial','fixture-1','--json').returncode,0)
   outputs=[]
   for label in ('A','B'):
    out=pathlib.Path(tmp)/label
    self.assertEqual(call('profile','--serial','fixture-1','--package','com.example.app','--duration','1','--sample-interval','0.4','--idle-observation','1','--output',str(out),'--no-journey').returncode,0)
    for name in ('manifest.json','metrics.json','timeline.csv','report.md'):self.assertTrue((out/name).exists())
    import json
    metrics=json.loads((out/'metrics.json').read_text())
    self.assertGreater(metrics['phase_summaries']['idle']['sample_count'],0)
    self.assertIn('during-workflow',[x['phase'] for x in metrics['gfxinfo_checkpoints']])
    self.assertIn('**Status: regression**',(out/'report.md').read_text())
    outputs.append(out)
   self.assertEqual(call('report',str(outputs[0])).returncode,0)
   self.assertEqual(call('compare',str(outputs[0]),str(outputs[1]),'--json').returncode,0)
