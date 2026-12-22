"""Generate an isolated probe from the frozen source, never edit the engine."""
import json
from pathlib import Path
import subprocess
import sys
from pipeline import package, verified, require

HEADER = r"""
#include <cstdlib>
#include <map>
#include <iostream>
namespace {
const int gate = std::getenv("SITE_GATE") ? std::atoi(std::getenv("SITE_GATE")) : 0;
int iteration = 0;
std::map<unsigned long long,unsigned> buckets;
struct DumpSites {
    ~DumpSites() {
        for (auto v : buckets) std::cerr << v.first << ' ' << v.second << '\n';
    }
} dumpSites;
bool recordCut(int ply, int eval, int alpha, int pieces, int moveIndex, bool check) {
    const int e = std::abs(eval);
    const int gap = alpha-eval;
    const bool near = e<300;
    const bool cut = gate==0 || (gate==1 ? near : !near);
    unsigned long long key = iteration;
    key = key*128 + ply;
    key = key*2 + (eval<0);
    key = key*6 + (e>=100)+(e>=200)+(e>=300)+(e>=450)+(e>=600);
    key = key*5 + (gap>=50)+(gap>=100)+(gap>=200)+(gap>=400);
    key = key*3 + (pieces>=13)+(pieces>=21);
    key = key*2 + (moveIndex>3);
    key = key*2 + check;
    key = key*2 + cut;
    ++buckets[key];
    return cut;
}
}
"""


def build(out):
    base = out.parent
    pkg = base/'cloud-packages/chilo-fp-10k-20261221'
    cfg,_ = package(pkg)
    src = base/'g4-1450-900-12/source'
    obj = base/'fp1-250-sprt-20261219/obj1/release-avx2'
    s = verified(src/'search.cpp','0cfb6246a9a73a7836be7b66dbd03e22074674267e320fafbab227328079a443').decode()
    files = []
    for name,digest in cfg['objects'].items():
        verified(obj/name,digest)
        if name!='search.avx2.o':
            files.append(obj/name)
    probe = Path(__file__).parent.parent/'probe.cpp'
    verified(probe,cfg['probe_source'])
    for old,new in [('Move iterationMoves[MAX_MOVES];','iteration = depth;\n        Move iterationMoves[MAX_MOVES];'),
                    ('futilityMargins[depth] <= alpha) {','''futilityMargins[depth] <= alpha &&
            (depth!=3 || recordCut(ply,staticEval,alpha,__builtin_popcountll(pos.occupancyAll),i,inCheckNow))) {''')]:
        require(s.count(old)==1,old)
        s = s.replace(old,new)
    (out/'site_search.cpp').write_text(HEADER+s)
    cmd = ['g++','-static','-std=c++17','-O3','-DNDEBUG','-DCHILO_AVX2','-mavx2',
           *cfg['flags'].split(),'-I',src,probe,out/'site_search.cpp',*files,'-o',out/'probe']
    subprocess.run(cmd,check=True)


if __name__=='__main__':
    build(Path(sys.argv[1]))
