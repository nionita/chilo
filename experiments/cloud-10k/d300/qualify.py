"""Cross-check the UCI choices against the historical runtime-margin driver."""
from pathlib import Path
import json,re,subprocess,sys
import chess

folder,prior=map(Path,sys.argv[1:])
records=[]
for root in json.loads((prior/'roots.json').read_bytes())[:8]:
    for margin in (0,300):
        args=[str(folder/f'd{margin}'),'--weights',str(prior/'weights.bin')]
        with subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as p:
            def until(marker):
                lines=[]
                for line in p.stdout:
                    lines.append(line)
                    if line.startswith(marker):
                        return ''.join(lines)
                raise ValueError(marker)
            print('uci',file=p.stdin,flush=True)
            opts=until('uciok')
            for name,val in [('Hash',24),('Rule50EvalDamping','false'),('QSFrontierChecks','true'),
                             ('PartialRootResult','true'),('SyzygyProbeLimit',0),('SearchTrace','true')]:
                assert 'option name '+name+' ' in opts
                print('setoption name',name,'value',val,file=p.stdin)
            print('isready',file=p.stdin,flush=True)
            until('readyok')
            print('position fen',root['start_fen'],'moves',*root['history'],file=p.stdin)
            print('go nodes 240000',file=p.stdin,flush=True)
            text=until('bestmove')
            print('quit',file=p.stdin,flush=True)
        q=dict(re.findall(r'(\w+)=(\S+)',text.split('search_trace')[-1]))
        request='\n'.join(['5 64 240000 0 0 - 0 0',root['start_fen'],root['fen'],' '.join(root['history']),''])
        ref=subprocess.check_output([prior/'reference',prior/'weights.bin','250','300',str(margin),'376','752','0','5','3'],
                                    input=request,text=True).splitlines()
        result=ref[-1].split()
        assert p.returncode==0 and q['nodes']==result[4]=='240000'
        assert q['selected_move']==result[1] and chess.Move.from_uci(result[1]) in chess.Board(root['fen']).legal_moves
        assert q['completed_nodes']==result[5] and q['completed_depth']==ref[-3].split()[0]
        assert q['completed_move']==ref[-3].split()[2]
        records.append([root['id'],margin,result,q])
assert any(records[i][2][5]!=records[i+1][2][5] for i in range(0,len(records),2))
(folder/'qualification.json').write_text(json.dumps(records))
