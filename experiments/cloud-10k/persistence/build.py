"""Generate a diagnostic search translation unit beside the frozen sources."""
from pathlib import Path
import hashlib,json,subprocess,sys
here=Path(__file__).resolve().parent
base,out=map(Path,sys.argv[1:])
src=base/'g4-1450-900-12/source'
old=base/'fp1-250-sprt-20261219/obj1/release-avx2'
parent=base/'cloud-packages/chilo-fp-deep-grid-20261222/manifest.json'
def verify(p,h):
    if hashlib.sha256(p.read_bytes()).hexdigest()!=h:
        raise ValueError(p)
verify(parent,'e2c38f1961b34b0c4b74c9ac2a560148c986ff43eb2c8b21f1af8939f5926060')
cfg=json.loads(parent.read_bytes())
for name,h in cfg['objects'].items():
    verify(old/name,h)
verify(src/'search.cpp','0cfb6246a9a73a7836be7b66dbd03e22074674267e320fafbab227328079a443')
probe=here.parent/'probe.cpp'
verify(probe,cfg['probe_source'])
def sub(text,a,b):
    if text.count(a)!=1: raise ValueError(a)
    return text.replace(a,b)
text=sub(probe.read_text(),'!= 3 && limits.parameters.futilityMaxDepth != 2','< 3 || limits.parameters.futilityMaxDepth > 5')
(out/'driver.cpp').write_text(text)
s=(src/'search.cpp').read_text()
s=sub(s,'const uint64_t ttKey = searchTTKey(pos);','''const persist::Parent identity{pos.state.hashKey,pos.state.halfMove,ply};
    auto* observed=persist::visit(identity);
    const uint64_t ttKey = searchTTKey(pos);''')
s=sub(s,'stats.futilityPrunes[depth]++;','persist::cut(observed,identity,move.bits,depth);\n            stats.futilityPrunes[depth]++;')
mark='if (shouldStop()) return alpha;\n        if (score > alpha) {\n            alpha = score;\n            bestMove = move;'
s=sub(s,mark,mark.replace('if (score > alpha)', 'persist::search(observed,move.bits,depth,score>alpha);\n        if (score > alpha)'))
s=sub(s,'Move iterationMoves[MAX_MOVES];','persist::iteration=depth;\n        Move iterationMoves[MAX_MOVES];')
s=sub(s,'preferredMove = bestMove;\n        result.completedNodes','persist::commit();\n        preferredMove = bestMove;\n        result.completedNodes')
(out/'instrumented.cpp').write_text('''#include "persistence.h"
#include "engine.h"
static_assert(MAX_SEARCH_DEPTH<=256);
''' + s + '\nvoid persistenceReport(){persist::report();}\n')
cmd=cfg['link'].split()+cfg['flags'].split()+['-I'+str(src),'-I'+str(here)]
obj=[old/n for n in cfg['objects'] if n!='search.avx2.o']
subprocess.run(cmd+[out/'driver.cpp',*obj,old/'search.avx2.o','-o',out/'reference'],check=True)
(out/'observed.cpp').write_text('void persistenceReport();\n'+sub(text,'if (!r.hasMove)','persistenceReport();\n    if (!r.hasMove)'))
subprocess.run(cmd+[out/'observed.cpp',*obj,out/'instrumented.cpp','-o',out/'probe'],check=True)
