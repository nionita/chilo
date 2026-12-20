set -eu
p=../fp1-250-sprt-20261219
s=../g4-1450-900-12/source
python3 - <<'PY'
from pathlib import Path
src=Path('../g4-1450-900-12/source/search.cpp').read_text()
mark='    orderMoves(pos, moves, moveCount, isValidMove(ttMove) ? &ttMove : nullptr, ply);'
assert src.count(mark)==1
src=src.replace(mark,mark+'''
    if (noiseSeed && depth==2 && !isPv && moveCount>=3) {
        const Move* pref = isValidMove(ttMove) ? &ttMove : nullptr;
        // Position-keyed tie breaking keeps repeated visits consistent.
        uint64_t state = noiseSeed ^ pos.state.hashKey;
        auto draw = [&]() {
            uint64_t z=(state+=0x9e3779b97f4a7c15ULL);
            z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;
            z=(z^(z>>27))*0x94d049bb133111ebULL;
            return z^(z>>31);
        };
        for(int i=1;i<moveCount;) {
            if(!isQuietMove(pos,moves[i])) { ++i; continue; }
            const int score=moveOrderScore(pos,moves[i],pref,ply);
            int end=i+1;
            while(end<moveCount && isQuietMove(pos,moves[end]) &&
                  moveOrderScore(pos,moves[end],pref,ply)==score) ++end;
            for(int j=end-1;j>i;--j) {
                int k=i+int(draw()%uint64_t(j-i+1));
                if(k!=j) { std::swap(moves[j],moves[k]); ++noiseSwaps; }
            }
            i=end;
        }
    }''')
probe=Path('probe.cpp').read_text().replace('    SearchLimits limits{};', '    noiseSeed = std::stoull(argv[8]);\n    SearchLimits limits{};')
probe=probe.replace(' << " 0 " << r.stats.qnodes',' << " " << noiseSwaps << " " << r.stats.qnodes')
assert 'noiseSwaps' in probe
Path('variant.cpp').write_text('#include <cstdint>\nstatic uint64_t noiseSeed, noiseSwaps;\n'+src+'\n'+probe)
PY
g++ -std=c++17 -O3 -DNDEBUG -DCHILO_AVX2 -mavx2 $(cat "$p/flags1.txt") -I"$s" variant.cpp $(find "$p"/obj1/release-avx2 -name '*.o' ! -name 'search*') -o probe
