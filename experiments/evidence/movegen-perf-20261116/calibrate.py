from pathlib import Path
import subprocess,json,statistics
r=Path(__file__).resolve().parent
for profile in ['default','logquiet']:
 for depth in [7,8]:
  cmd=['taskset','-c','2',str(r/'reference-avx2'),str(r/'weights.bin'),str(r/'calibration.fen'),str(depth),profile]
  x=subprocess.run(cmd,capture_output=True,text=True,check=True,timeout=180)
  (r/f'calibration-{profile}-d{depth}.jsonl').write_text(x.stdout)
  rows=[json.loads(l) for l in x.stdout.splitlines()]
  print(profile,depth,'seconds',round(sum(y['ns'] for y in rows)/1e9,3),'median_ms',round(statistics.median(y['ns'] for y in rows)/1e6,2),'max_ms',round(max(y['ns'] for y in rows)/1e6,2),flush=True)
