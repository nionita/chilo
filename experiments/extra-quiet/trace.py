from pathlib import Path
import subprocess,json
for r in json.load(open('roots.json'))['roots']:
    if r['id'] not in ['validation-opening-071','validation-opening-169','validation-middlegame-197']:continue
    print(r['id'])
    record=json.loads(Path('validation',r['id']+'.json').read_text())
    for key,m,extra in [('2+',300,2),('2-300',300,0),('2-450',450,0)]:
        req='\n'.join(['2 64 500000 0 0 - 0 0',r['start_fen'],r['fen'],' '.join(r['history']),''])
        out=subprocess.check_output(['./probe','weights.bin','250',str(m),'174','501','752','0',str(extra),'3'],input=req,text=True).splitlines()
        _,u,s,h,n,c,*_=out.pop().split()
        assert [int(h),int(n),u,int(s),int(c)]==record['lanes'][key]['fixed'][:5]
        print(key,out[-3:])
r=next(r for r in json.load(open('roots.json'))['roots'] if r['id']=='validation-opening-071')
req='\n'.join(['2 9 100000000 0 0 - 0 0',r['start_fen'],r['fen'],' '.join(r['history']),''])
print(r['id'],subprocess.check_output(['./probe','weights.bin','250','300','174','501','752','0','2','3'],input=req,text=True).splitlines()[-1])
