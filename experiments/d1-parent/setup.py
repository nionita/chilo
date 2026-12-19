from pathlib import Path
import hashlib,json,subprocess
here=Path.cwd()
old=here.parent/'futility-local-risk-100-20261217'
r=json.load(open(old/'receipt.json'))
for path,h in r['hashes'].items():
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h
inc=(old/'instrumented_search.inc').read_text()
inc=inc.replace('std::vector<Observation> observations;', """std::vector<Observation> observations;
struct Visit {int parent, index;};
std::vector<Visit> outcomes;
std::vector<int> chosen;
int counter=0;
FILE* ranks=nullptr;""")
i=inc.index('    int quietMoveCount = 0;',inc.index('const bool observe ='))
inc=inc[:i]+Path('rank.inc').read_text()+inc[i:]
i=inc.index('        if (observe && i > 0 && quiet')
inc=inc[:i]+"""        if (parentNumber && i>0 && quiet && !givesCheck)
            outcomes.push_back({parentNumber,i});
"""+inc[i:]
Path('instrumented_search.inc').write_text(inc)
p=(old/'probe.cpp').read_text().replace('    std::cout << "result', '''    auto g=std::fopen(std::getenv("QS_FILE"),"wb");
    if (!g || std::fwrite(outcomes.data(),sizeof(Visit),outcomes.size(),g)!=outcomes.size() || std::fclose(g))
        throw std::runtime_error("outcomes write failed");
    std::cout << "result''')
p=p.replace('    const SearchResult result', """    auto list=std::fopen(std::getenv("PICKS"),"r");
    ranks=std::fopen(std::getenv("RANKS"),"w");
    if (!list || !ranks) throw std::runtime_error("file error");
    int pick;
    while (std::fscanf(list,"%d",&pick)==1) chosen.push_back(pick);
    std::fclose(list);
    const SearchResult result""").replace('    auto f = std::fopen', """    if (std::fclose(ranks)) throw std::runtime_error("rank output failed");
    auto f = std::fopen""")
Path('probe.cpp').write_text(p)
cmd=[x.replace(str(old),str(here)) for x in r['compiler']]
Path('compiler.json').write_text(json.dumps(cmd))
subprocess.run(cmd,check=True)
