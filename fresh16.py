"""New suites testing changed source formats, fewer observations and hidden exceptions."""
import gzip,json,sys
from pathlib import Path
from collections import Counter,defaultdict
from julius.core import require,canonical
from julius.mixed import infer
from julius.operation import Operation,decide
from julius.reconstruct import INDEX
from julius.live import parents
from study16 import zero,vincent
from worlds16 import suite
from score13 import votes

FRESH=range(162000,162010)
MODES=('xor','mixed','gated','sparse')


def setup(seed,mode):
    from random import Random
    source,tasks,truth=suite(seed,'novel')
    feature=truth()[0]
    r=Random(seed)
    from itertools import product
    xs=list(product(range(2),repeat=6))
    r.shuffle(xs)
    _,a,b,c,_,_=r.sample(range(6),6)
    for j,t in enumerate(source):
        q=(a,b,c)[j]
        def label(x):
            f=feature[INDEX[x]]
            if mode=='xor' or (j==0 and mode!='gated'):return f^x[q]
            return (f|x[q]) if j==1 else (f&x[q])
        for k in ('train','audit'):t[k]=[(x,label(x)) for x,y in t[k]]
        if mode=='sparse':t['train']=t['train'][:12]
    return source,tasks[:2],truth


def trial(s,mode,rev):
    source,tasks,_=setup(s,mode)
    a=decide(source)
    b=infer(source)
    if rev:
        require(canonical(infer(source[::-1]))==canonical(b),'source order')
    ops=dict(original=a['op'],expanded=b['op'])
    results=[]
    for t in (tasks[::-1] if rev else tasks):
        v=vincent(t)
        outputs={}
        for k in (list(ops)[::-1] if rev else ops):
            op=ops[k]
            path=a['base']['selected'] if k=='original' else ()
            outputs[k]=zero(t,path,Operation(op) if op else None)
        results.append(dict(v=v,z=outputs))
    return dict(seed=s,mode=mode,a=a,b=b,results=results[::-1] if rev else results)


def score(rows):
    require([(r['seed'],r['mode']) for r in rows]==[(s,m) for s in FRESH for m in MODES],'inventory')
    counts=defaultdict(lambda:defaultdict(Counter))
    for row in rows:
        mode=row['mode']
        src,tasks,truth=setup(row['seed'],mode)
        original,expanded=decide(src),infer(src)
        require(canonical([original,expanded])==canonical([row['a'],row['b']]),'grammar')
        feature,ya,yb,_=truth()
        held=set(tasks[0]['target'])
        require(all(held.isdisjoint(x for x,y in t['train']+t['audit']) for t in src+tasks),'leak')
        for k,record in [('original',original),('expanded',expanded)]:
            c=counts[mode][k]
            op=record['op']
            c['admitted']+=int(op is not None)
            c['recovered']+=int(op is not None and list(Operation(op).compile())==feature)
            c['projections']+=(original['search'] if k=='original' else expanded)['projections']
            for t,values,result in zip(tasks,(ya,yb),row['results'],strict=True):
                z,v=result['z'][k],result['v']
                p=votes(dict(zero=z['preds'],vincent=v['preds'],admitted=z['admitted'],audit=v['audit']))['combined']
                for x,output in zip(t['target'],p,strict=True):
                    c['held' if output is None else 'correct' if output==values[INDEX[x]] else 'wrong']+=1
                    c['exception_errors']+=int(output is not None and output!=1-values[INDEX[x]])
    return counts


if __name__=='__main__':
    rev='--reverse' in sys.argv[4:]
    jobs=[(s,k) for s in FRESH for k in MODES]
    with parents(sys.argv[2:4]) as paths:
        sys.path[:0]=[str(paths[k]) for k in ('zero','vincent')]
        data=[trial(s,m,rev) for s,m in (jobs[::-1] if rev else jobs)]
    if rev:data.reverse()
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(data),mtime=0))
    print(json.dumps(score(data),indent=2,sort_keys=True))
