from pathlib import Path
import hashlib,json,subprocess
here=Path.cwd()
old=here.parent/'futility-parent-five-20261220'
subprocess.run(['sha256sum','-c','SHA256SUMS','--quiet'],cwd=old,check=True)
receipt=json.load(open(old/'receipt.json'))
for path,h in receipt.items():
    p=old/path
    assert hashlib.sha256(p.read_bytes()).hexdigest()==h
inc=(old/'instrumented_search.inc').read_text()
a=inc.index('    if (parentNumber && std::binary_search')
b=inc.index('    int quietMoveCount',a)
c=inc.index('\n}\n\n}  // namespace',b)
body=inc[b:c]
body=body.replace('        if (cutFutility) {','        if (cutFutility || (mask && i>0 && quiet && !givesCheck)) {')
body=body.replace('        if (parentNumber) {','        if (!replay && parentNumber) {').replace('if (observe && i >','if (!replay && observe && i >')
body=body.replace('        if (score >= beta) {','        if (score >= beta) {\n            cutoffKind=(i>0 && quiet && !givesCheck) ? 2 : 1;')
assert body.count('cutoffKind=')==1
inc=inc[:a]+Path('warm.inc').read_text().replace('LOOP_BODY',body)+inc[c:]
inc=inc.replace('void storeTT(uint64_t key,','''std::vector<std::pair<TTEntry*,TTEntry>> journal;
bool recording=false;
void storeTT(uint64_t key,''').replace('    entry.key = key;', '    if (recording) journal.emplace_back(&entry,entry);\n    entry.key = key;')
assert inc.count('journal.emplace_back')==1
Path('instrumented_search.inc').write_text('#include <cstring>\n'+inc)
Path('probe.cpp').write_bytes((old/'probe.cpp').read_bytes())
cmd=[x.replace(str(old),str(here)) for x in json.load(open(old/'compiler.json'))]
Path('compiler.json').write_text(json.dumps(cmd))
subprocess.run(cmd,check=True)
