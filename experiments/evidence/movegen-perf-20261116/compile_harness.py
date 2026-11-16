from pathlib import Path
import subprocess
r=Path(__file__).resolve().parent
for side in ['reference','candidate']:
 for arch in ['scalar','avx2']:
  mode='release' if arch=='scalar' else 'release-avx2'
  cmd=['g++','-std=c++17','-O3','-DNDEBUG','-I',str(r/side),str(r/'harness.cpp')]+(['-DCHILO_AVX2','-mavx2'] if arch=='avx2' else [])+[str(p) for p in sorted((r/side/'build'/mode).glob('*.o')) if not p.name.startswith('search.')]+['-o',str(r/(side+'-'+arch))]
  subprocess.run(cmd,check=True)
