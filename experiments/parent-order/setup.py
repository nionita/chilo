from pathlib import Path
import json,subprocess
here=Path.cwd()
old=here.parent/'futility-warm-20261220'
for f in ['SHA256SUMS','results.sha256']:
    subprocess.run(['sha256sum','-c',f,'--quiet'],cwd=old,check=True)
s=(old/'instrumented_search.inc').read_text()
s=s.replace('int depth,ply,gap,seen,warm;', 'int depth,ply,gap,seen,warm,rank,preferred;')
s=s.replace('outcomes.push_back({depth,ply,alpha-staticEval,0,0});','outcomes.push_back({depth,ply,alpha-staticEval,0,0,0,int(isValidMove(ttMove) && movesEqual(moves[0],ttMove))});')
s=s.replace('if (score >= beta) record.warm = eligible ? 2 : 1;', 'if (score >= beta) {record.warm = eligible ? 2 : 1; record.rank=i+1;}')
s=s.replace('bool replay, bool mask,','bool replay, int protect,')
s=s.replace('(mask && i>0 && quiet && !givesCheck)', '(protect>=0 && i!=protect && i>0 && quiet && !givesCheck)')
s=s.replace('loop(depth,alpha,pos,false,false,','loop(depth,alpha,pos,false,-1,')
s=s.replace('        for(int h=0;h<=2;++h) {','''        std::vector<int> eligible;
        for(int j=1;j<moveCount;++j) {
            if(!isQuietMove(pos,moves[j])) continue;
            Position tmp=pos;
            UndoState un;
            doMove(tmp,moves[j],un);
            if(!inCheck(tmp,tmp.state.sideToMove)) eligible.push_back(j);
        }
        if(eligible.empty()) throw std::runtime_error("no eligible move");
        std::mt19937_64 rng(uint64_t(parentNumber) ^ pos.state.hashKey ^ 20261220ULL);
        const int randomIndex=std::uniform_int_distribution<int>(0,eligible.size()-1)(rng);
        std::fprintf(ranks," %d %d %d",int(eligible.size()),eligible.front(),randomIndex);
        for(int h : {0,2}) {''')
s=s.replace('for(int mask=0;mask<=1;++mask) {','''for(int arm=0;arm<4;++arm) {
                int protect = arm==0 ? -1 : arm==1 ? 0 : arm==2 ? eligible.front() : eligible[randomIndex];''')
s=s.replace('copy,true,mask,','copy,true,protect,').replace('(mask && kind==2)','(arm==1 && kind==2)')
assert 'mask &&' not in s
Path('instrumented_search.inc').write_text(s)
Path('probe.cpp').write_bytes((old/'probe.cpp').read_bytes())
cmd=[x.replace(str(old),str(here)) for x in json.load(open(old/'compiler.json'))]
Path('compiler.json').write_text(json.dumps(cmd))
subprocess.run(cmd,check=True)
