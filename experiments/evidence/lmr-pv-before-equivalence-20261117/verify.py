from pathlib import Path
import subprocess,json,hashlib
r=Path.cwd(); old=r/'build/movegen-perf-20261116'; out=r/'experiments/evidence/lmr-pv-before-equivalence-20261117'; b=r/'build/lmr-pv-equivalence';b.mkdir(exist_ok=True)
summary=[]
for arch,mode,flags in [('scalar','release',[]),('avx2','release-avx2',['-DCHILO_AVX2','-mavx2'])]:
 rows=[]
 for side in ['reference','candidate']:
  src=old/side; exe=b/f'{side}-{arch}'
  subprocess.run(['g++','-std=c++17','-O3','-DNDEBUG','-I',str(src),str(out/'harness.cpp'),*flags,*[str(p) for p in sorted((src/'build'/mode).glob('*.o')) if not p.name.startswith('search.')],'-o',str(exe)],check=True)
  dest=out/f'{side}-{arch}.jsonl'
  with dest.open('w') as f: subprocess.run([str(exe),str(old/'weights.bin'),str(old/'roots.fen'),'7','logquiet'],stdout=f,check=True)
  rows.append([json.loads(x) for x in dest.read_text().splitlines()])
 assert len(rows[0])==len(rows[1])==1000
 for a,c in zip(*rows):
  a.pop('ns');c.pop('ns');assert a==c,(arch,a['index'])
 assert sum(x['stats'][3] for x in rows[0])>0
 summary.append({'architecture':arch,'roots':1000,'exact_equivalence':True,'pv_reductions':sum(x['stats'][3] for x in rows[0])})
(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(summary)
