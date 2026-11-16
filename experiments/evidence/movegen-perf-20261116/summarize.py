from pathlib import Path
import json,statistics,math,collections
r=Path(__file__).resolve().parent
roots=json.loads((r/'roots.json').read_text())
def percentile(xs,p):
 xs=sorted(xs);a=(len(xs)-1)*p;lo=int(a);hi=min(lo+1,len(xs)-1);return xs[lo]+(xs[hi]-xs[lo])*(a-lo)
def phase(x):return 'opening' if x['ply']<=20 else 'endgame' if x['pieces']<=12 else 'middlegame'
summary={'groups':{},'phase_definition':'opening: game ply <=20; otherwise endgame: <=12 pieces; otherwise middlegame','corpus_phase_counts':dict(collections.Counter(phase(x) for x in roots))}
for arch in ['avx2','scalar']:
 for profile in ['default','logquiet']:
  paths=[r/'raw'/f'{arch}-{profile}-p{p}-{s}.jsonl' for p in range(4) for s in ['reference','candidate']]
  if not all(p.exists() and len(p.read_text().splitlines())==1000 for p in paths):continue
  data={(p,s):[json.loads(l) for l in (r/'raw'/f'{arch}-{profile}-p{p}-{s}.jsonl').read_text().splitlines()] for p in range(4) for s in ['reference','candidate']}
  semantic=lambda x:{k:v for k,v in x.items() if k!='ns'}
  assert all(semantic(data[p,s][i])==semantic(data[0,'reference'][i]) for p in range(4) for s in ['reference','candidate'] for i in range(1000))
  times={s:[statistics.median(data[p,s][i]['ns'] for p in range(4)) for i in range(1000)] for s in ['reference','candidate']}
  ratios=[times['candidate'][i]/times['reference'][i] for i in range(1000)]
  totals={s:sum(x['ns'] for p in range(4) for x in data[p,s])/1e9 for s in ['reference','candidate']}
  nodes=sum(x['nodes'] for p in range(4) for x in data[p,'reference'])
  passes=[sum(x['ns'] for x in data[p,'candidate'])/sum(x['ns'] for x in data[p,'reference']) for p in range(4)]
  g={'positions':1000,'passes':4,'equivalence_mismatches':0,'total_seconds':totals,'total_nodes_per_side':nodes,'aggregate_nps':{s:nodes/totals[s] for s in totals},'time_ratio':totals['candidate']/totals['reference'],'speedup':totals['reference']/totals['candidate'],'pass_time_ratios':passes,'ratio_of_per_root_medians':{'median':statistics.median(ratios),'geomean':math.exp(statistics.mean(math.log(v) for v in ratios)),'p10':percentile(ratios,.1),'p90':percentile(ratios,.9)},'regressed_roots':sum(v>1 for v in ratios),'roots_under_1ms_reference':sum(v<1e6 for v in times['reference']),'phases':{},'worst_regressions':[]}
  for label in ['opening','middlegame','endgame']:
   indices=[i for i,x in enumerate(roots) if phase(x)==label]
   tt={s:sum(data[p,s][i]['ns'] for p in range(4) for i in indices)/1e9 for s in times}
   g['phases'][label]={'positions':len(indices),'total_seconds':tt,'time_ratio':tt['candidate']/tt['reference']}
  for i in sorted(range(1000),key=lambda i:ratios[i],reverse=True)[:10]:
   g['worst_regressions'].append({'index':i,'fen':roots[i]['fen'],'phase':phase(roots[i]),'median_time_ratio':ratios[i],'reference_ms':times['reference'][i]/1e6,'candidate_ms':times['candidate'][i]/1e6,'pass_ratios':[data[p,'candidate'][i]['ns']/data[p,'reference'][i]['ns'] for p in range(4)]})
  summary['groups'][arch+'-'+profile]=g
(r/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
for k,g in summary['groups'].items():print(k,'time ratio',round(g['time_ratio'],4),'speedup',round(g['speedup'],3),'pass ratios',[round(v,4) for v in g['pass_time_ratios']],'regressed',g['regressed_roots'])
