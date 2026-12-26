from run import *
import sys
os.chdir(sys.argv[1])
roots=json.loads(Path('roots.json').read_bytes())
times=[0.,0.]
for i in [0]:
    for k,b in ORDER:
        pair=[]
        for j,exe in enumerate(['./reference','./probe']):
            start=time.monotonic()
            x=probe(roots[i],k,b,exe)
            times[j]+=time.monotonic()-start
            if j:
                validate(x,k,b)
            pair.append({a:v for a,v in x.items() if a not in ('cells','next')})
        require(pair[0]==pair[1],(k,b,pair))
        print(k,b,'parity',pair[0]['cuts'],times)
