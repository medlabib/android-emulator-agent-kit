from unittest import mock as mock_module
import json, tempfile, unittest
from pathlib import Path
from android_lab.adb import AdbClient, validate_package, validate_serial, AdbError
from android_lab.collectors.gfxinfo import parse_gfxinfo
from android_lab.collectors.meminfo import parse_meminfo
from android_lab.collectors.cpu import parse_cpuinfo, parse_top, parse_proc_stat, parse_status, parse_loadavg
from android_lab.collectors.battery import parse_battery, parse_batterystats
from android_lab.collectors.thermal import parse_thermal
from android_lab.collectors.health import parse_health
from android_lab.schema import Metric

class ParserTests(unittest.TestCase):
 def test_gfxinfo_budgets_percentiles_and_empty(self):
  rows='Flags,IntendedVsync,Vsync,FrameCompleted\n0,0,0,16000000\n1,20000000,20000000,40000000\n0,50000000,50000000,90000000'
  for hz,budget in ((60,16.667),(90,11.111),(120,8.333)):
   x=parse_gfxinfo('---PROFILEDATA---\n'+rows,hz);self.assertEqual(x['budget_ms'],round(1000/hz,3));self.assertEqual(x['total_frames'],3)
  self.assertEqual(x['janky_frames'],3);self.assertAlmostEqual(x['janky_percentage'],100);self.assertEqual(x['p50_ms'],20)
  self.assertEqual(parse_gfxinfo('broken')['status'],'unavailable')
 def test_memory_versions_empty_and_units(self):
  x=parse_meminfo('Java Heap: 2048\nNative Heap: 1024\nTotal PSS: 4096\nTOTAL 8192');self.assertEqual(x['total_pss_mb'],4);self.assertEqual(parse_meminfo('')["status"],'unavailable')
 def test_cpu_parsers_and_malformed(self):
  self.assertEqual(parse_cpuinfo('  12% 1234/com.foo.app: x','com.foo.app')['process_cpu_percent'],12)
  self.assertEqual(parse_top('PID USER %CPU NAME\n7 u 5% com.foo.app','com.foo.app')['process_cpu_percent'],5)
  self.assertEqual(parse_proc_stat('garbage')['status'],'unavailable');self.assertEqual(parse_status('Threads: 8')['threads'],8);self.assertEqual(parse_loadavg('0.1 0.2 0.3')['load_15m'],0.3)
 def test_battery_thermal_health(self):
  b=parse_battery('level: 85\ntemperature: 321\nvoltage: 4000\nstatus: 2');self.assertEqual(b['temperature_c'],32.1);self.assertEqual(b['power_attribution']['status'],'unsupported')
  self.assertEqual(parse_batterystats('nothing')['status'],'unavailable')
  self.assertEqual(parse_thermal('Thermal Status: 3')['status_name'],'severe');self.assertEqual(parse_thermal('')['status'],'unavailable')
  h=parse_health('FATAL EXCEPTION\nANR in foo','Process foo died');self.assertEqual((h['crashes'],h['ans'],h['restarts']),(1,1,1))
 def test_validation_and_metric_schema(self):
  self.assertEqual(validate_package('com.example.app'),'com.example.app')
  for v in ('com..bad','x;id'):
   with self.assertRaises(ValueError):validate_package(v)
  with self.assertRaises(ValueError):validate_serial('x;bad')
  d=Metric(1,'ms','measured','high').to_dict();self.assertEqual(set(d),{'value','unit','status','confidence','limitations','source','timestamp'})
  with self.assertRaises(ValueError):Metric(status='pass')
 @mock_module.patch('android_lab.adb.subprocess.run')
 def test_adb_command_timeout_explicit_serial(self,mock_run):
  import subprocess
  mock_run.side_effect=subprocess.TimeoutExpired(['adb'],1)
  c=AdbClient('adb');self.assertEqual(c.executable,'adb')
  with self.assertRaises(ValueError):c.device_run('', 'shell','id')
  with self.assertRaisesRegex(AdbError,'timed out'):c.run(['devices'],timeout=1)

class SessionTests(unittest.TestCase):
 def test_fake_session_artifacts_and_phases(self):
  from android_lab.session import ProfileSession
  fixture=Path(__file__).parent/'fixtures'
  class FakeAdb:
   def device_run(self,serial,*args,**kwargs):
    joined=' '.join(args)
    if 'getprop' in joined:
     prop=args[-1];return {'ro.build.version.release':'14','ro.build.version.sdk':'34','ro.product.manufacturer':'Google','ro.product.model':'Pixel','ro.build.fingerprint':'test/fingerprint'}.get(prop,'')
    if 'dumpsys display' in joined:return 'mRefreshRate=120.0'
    if 'wm size' in joined:return 'Physical size: 1080x2400'
    if 'wm density' in joined:return 'Physical density: 420'
    if 'cat /proc/meminfo' in joined:return 'MemTotal: 8000000 kB'
    if 'df /data' in joined:return '/data 100 20 80'
    if 'SurfaceFlinger' in joined:return 'GLES renderer: fixture GPU'
    if 'dumpsys battery' in joined:return (fixture/'battery.txt').read_text()
    if 'thermalservice' in joined:return (fixture/'thermalservice.txt').read_text()
    if ' id' in joined:return 'uid=2000(shell)'
    if 'dumpsys package' in joined:return 'versionName=1.2 versionCode=12'
    if 'gfxinfo' in joined:return (fixture/'gfxinfo_framestats.txt').read_text()
    if 'dumpsys meminfo' in joined:return (fixture/'meminfo.txt').read_text()
    if 'dumpsys cpuinfo' in joined:return (fixture/'cpuinfo.txt').read_text()
    if 'pidof' in joined:return '1234'
    if '/proc/1234/stat' in joined:return '1234 (app) S 0 0 0 0 0 0 0 0 0 0 12 5'
    if '/proc/1234/status' in joined:return 'Threads: 10'
    if '/proc/loadavg' in joined:return '0.10 0.20 0.30 1/100 1'
    if 'logcat' in joined:return (fixture/'logcat.txt').read_text()
    if 'batterystats' in joined:return 'Wake lock fixture'
    return ''
  with tempfile.TemporaryDirectory() as tmp:
   s=ProfileSession(FakeAdb(),'device-1','com.example.app',tmp);s.mark('interaction');s.sample(0);s.sample(1);metrics=s.finish()
   for name in ('manifest.json','metrics.json','timeline.csv','report.md'):
    self.assertTrue((Path(tmp)/name).exists(),name)
   self.assertIn('interaction',(Path(tmp)/'timeline.csv').read_text())
   self.assertEqual(json.loads((Path(tmp)/'manifest.json').read_text())['schema_version'],1)
