"""New laws outside the primary case list. No target output enters process()."""
from concurrent.futures import ThreadPoolExecutor
from collections import Counter,defaultdict
from pathlib import Path
import gzip,sys,json
from study20 import binary,numbers,grids
from julius.live import parents
from julius.core import canonical,require
from run20 import process


def batch():
    rules={'bits':(binary,{'and':lambda x:x[1]&x[3],'parity3':lambda x:x[0]^x[1]^x[4],
                           'nested':lambda x:x[0]^(x[1]&x[2]),'pair_equal':lambda x:int(x[0]==x[5])}),
           'numbers':(numbers,{'product_sum':lambda x:sum(x)*len(x),'squares':lambda x:sum(a*a for a in x),
                          'ends':lambda x:x[0]+x[-1],'minimum':min}),
           'grids':(grids,{'mirror':lambda x:tuple(row[::-1] for row in x),
                          'half_turn':lambda x:tuple(row[::-1] for row in x[::-1]),
                          'row_cycle':lambda x:x[1:]+x[:1],'last':lambda x:tuple(x[-1] for _ in x)})}
    for domain,(gen,fs) in rules.items():
        for s in range(202000,202006):
            tr,a,p,t,_=gen(s)
            for k,f in fs.items():
                def pairs(xs):return [(x,f(x)) for x in xs]
                req=dict(domain=domain,train=pairs(tr),audit=pairs(a),pool=pairs(p),targets=t)
                yield f'{domain}/{k}/{s}',json.loads(canonical(req)),json.loads(canonical(list(map(f,t))))


def score(data):
    c=defaultdict(Counter)
    require(set(data)=={n for n,_,_ in batch()},'inventory')
    for n,r,truth in batch():
        for d,y in zip(data[n]['decisions'],truth,strict=True):
            for k in ('julius','direct','combined','zero','vincent'):
                v=d['parents'].get(k) if k in ('zero','vincent') else d[k]
                w=int(v!=None and v!=y)
                h=int(v==None)
                for group in ('all',n.split('/')[0],n.rsplit('/',1)[0]):
                    c[group+'/'+k].update(correct=1-h-w,wrong=w,held=h,loss=6*w+h)
    return c


if __name__=='__main__':
    rev='--reverse' in sys.argv[4:]
    requests=[(n,r) for n,r,y in batch()]
    with parents(sys.argv[2:4]) as roots,ThreadPoolExecutor(3) as pool:
        data=dict(pool.map(lambda pair:(pair[0],process(pair[1],roots,rev)),requests[::-1] if rev else requests))
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(data),mtime=0))
    print(json.dumps(score(data),indent=2,sort_keys=True))
