import hashlib,json,subprocess,time
from pathlib import Path
root=Path.cwd();p=root/'experiments/evidence/rule50-eval-damping-20261117';exe=root/'build/rule50-diagnostic/release-avx2/selfplay_collect'
sha=lambda f:hashlib.sha256(Path(f).read_bytes()).hexdigest()
cfg=json.loads((p/'match-off.json').read_text())
assert sha(cfg['weights'])=='3ff2e4047e308f714e2f970fdd2146f71d26108a0491744c53b7f0417d7c1d0e'
receipt={'source_commit':'3287cdf843ffc30e8003103567e49baac360d082','executable':str(exe),'executable_sha256':sha(exe),'weights':cfg['weights'],'weights_sha256':sha(cfg['weights']),'profile':'search-01-logquiet','build_flags':'-DCHILO_AVX2 -mavx2 -O3 -DNDEBUG -DCHILO_FUTILITY_MAX_DEPTH=5 -DCHILO_FUTILITY_MARGINS=0,0,40,158,488,754,0,0 -DCHILO_RFP_ENABLED=0','worker_count':1,'nodes_per_move':120000,'divisor':200,'adjudication':'disabled; natural terminal outcomes; maxmoves 100','inputs_sha256':{name:sha(p/name) for name in ['match-off.json','match-on.json','openings.fen','cases.json']},'wdl_files':{f.name:sha(f) for f in sorted(Path(cfg['syzygy']['path']).glob('*.rtbw'))}}
(p/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
for label in ['off','on']:
 assert sha(exe)==receipt['executable_sha256']
 print('Starting',label,flush=True)
 with (p/f'console-{label}.log').open('w') as log:
  subprocess.run(['nice','-n','10',str(exe),'--match-config',str(p/f'match-{label}.json'),'--run-dir',str(root/f'build/rule50-diagnostic/run-{label}')],stdout=log,stderr=subprocess.STDOUT,check=True)
 for name in ['games.jsonl']:
  shutil_name=p/f'{label}-{name}'
  shutil_name.write_bytes((root/f'build/rule50-diagnostic/run-{label}'/name).read_bytes())
 print('Finished',label,flush=True)
