"""Small cold qualification panel, separate from match openings."""
import sys,json,subprocess,re,concurrent.futures
from pathlib import Path
import chess
b,g=map(Path,sys.argv[1:])
roots=[json.loads(line)['root'] for line in (g/'queue').read_bytes().splitlines()[:96]]
def run(tag):
    rows=[]
    for r in roots:
        p=subprocess.Popen(['./'+tag,'--weights','net.bin'],cwd=b,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        def send(s):
            print(s,file=p.stdin,flush=True)
        send('uci')
        def until(s):
            lines=[]
            for l in p.stdout:
                lines.append(l)
                if l.startswith(s):return ''.join(lines)
            raise RuntimeError(tag)
        u=until('uciok')
        for k,v in [('Hash',24),('Rule50EvalDamping','false'),('QSFrontierChecks','true'),('PartialRootResult','true'),('SyzygyProbeLimit',0),('SearchTrace','true')]:
            assert 'option name '+k+' ' in u
            send(f'setoption name {k} value {v}')
        send('isready')
        until('readyok')
        send('position fen '+r['start_fen']+' moves '+' '.join(r['history']))
        send('go nodes 240000')
        log=until('bestmove')
        send('quit')
        assert p.wait(timeout=5)==0
        q=dict(re.findall(r'(\w+)=(\S+)',log.split('search_trace')[-1]))
        assert q['nodes']=='240000' and chess.Move.from_uci(q['selected_move']) in chess.Board(r['fen']).legal_moves
        trace=[int(m) for m in re.findall(r'info depth \d+ score (?:cp|mate) -?\d+ nodes (\d+)',log)]
        rows.append([r['id'],int(q['completed_depth']),trace[:int(q['completed_depth'])],q['selected_move']])
    return rows
names=['step3','step4','step5','original']
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    data=dict(zip(names,pool.map(run,names)))
(b/'qualification.json').write_text(json.dumps(data))
