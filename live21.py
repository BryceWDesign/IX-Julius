"""Fresh native batches and an observationally indistinguishable target-only shift."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json,gzip,sys
from julius.core import canonical,require
from julius.compat import build,resume,receipt
from julius.live import parents
from run20 import process
from study20 import cases

CTX=('native-study','v1','study20-generator')


def samples():
    for c in cases():
        if c['family'] not in ('xor','one_flip','total','changed','flip','height_change'):continue
        def pairs(k):return [(c['inputs'][i],c['labels'][i]) for i in c[k]]
        request=dict(domain=c['domain'],train=list(zip(c['train'],c['training'])),audit=pairs('audit'),
                     pool=pairs('pool'),targets=[x for x,y in pairs('target')])
        yield str(c['seed'])+'/'+c['family'],json.loads(canonical(request))


def run(item,roots,rev):
    n,r=item
    result=process(r,roots,rev)
    packet=build(r,result,*CTX,1)
    return n,[json.loads(packet),receipt(packet)]


def audit(data):
    require(set(data)=={n for n,r in samples()},'inventory')
    seen={}
    shared=0
    for n,r in samples():
        obj,anchor=data[n]
        values,_=resume(canonical(obj),anchor,r,*CTX,1)
        require(values['julius']==[d['julius'] for d in obj['result']['decisions']],'native')
        seen[n]=canonical(r),anchor,values['julius']
    for s in range(201000,201006):
        a,b=[seen[str(s)+'/'+name] for name in ('xor','one_flip')]
        require(a==b,'visible twin')
        shared+=int(a[2][0] is not None)
    return dict(restores=len(data),twins=6,answered_changed_points=shared)


if __name__=='__main__':
    rev='--reverse' in sys.argv[4:]
    jobs=list(samples())
    with parents(sys.argv[2:4]) as roots,ThreadPoolExecutor(3) as pool:
        data=dict(pool.map(lambda pair:run(pair,roots,rev),jobs[::-1] if rev else jobs))
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(data),mtime=0))
    print(audit(data))
