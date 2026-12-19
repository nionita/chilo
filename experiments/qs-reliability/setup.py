from pathlib import Path
import hashlib,json,subprocess
here=Path.cwd()
old=here.parent/'futility-local-risk-100-20261217'
r=json.load(open(old/'receipt.json'))
for path,h in r['hashes'].items():
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h
inc=(old/'instrumented_search.inc').read_text()
i=inc.index('        popSearchHistory(savedLastValid',inc.index('const auto nodesBefore = nodes;',inc.index('const bool observe =')))
inc=inc[:i]+Path('replay.inc').read_text()+inc[i:]
inc=inc.replace('std::vector<Observation> observations;', 'std::vector<Observation> observations; std::vector<unsigned char> outcomes;')
Path('instrumented_search.inc').write_text(inc)
p=(old/'probe.cpp').read_text().replace('    std::cout << "result', '''    auto g=std::fopen(std::getenv("QS_FILE"),"wb");
    if (!g || std::fwrite(outcomes.data(),1,outcomes.size(),g)!=outcomes.size() || std::fclose(g))
        throw std::runtime_error("outcomes write failed");
    std::cout << "result''')
Path('probe.cpp').write_text(p)
cmd=[x.replace(str(old),str(here)) for x in r['compiler']]
Path('compiler.json').write_text(json.dumps(cmd))
subprocess.run(cmd,check=True)
