import sys,json,gzip
from pathlib import Path
from random import Random
from itertools import combinations
from functools import lru_cache
from collections import Counter,defaultdict
from julius.core import canonical,require
from julius.investigate import Inquiry,masks,POINTS,PAIRS
from julius.live import parents
from study17 import run
from worlds18 import make,LAWS
from score18 import native_answers,outcome
SEEDS=range(182000,182032)


@lru_cache(1)
def expanded():
    result=set(masks())
    for region in masks():
        if len(region)!=16:continue
        free=[i for i in range(6) if all(tuple(v^(j==i) for j,v in enumerate(x)) in region for x in region)]
        require(len(free)==2,'free axes')
        a,b=free
        cells=[frozenset(x for x in region if 2*x[a]+x[b]==i) for i in range(4)]
        for m in range(16):
            result.add(frozenset().union(*(cell for i,cell in enumerate(cells) if m>>i&1)))
    return frozenset(result)


class Broad(Inquiry):
    def __init__(self,known,pool,targets,method):
        super().__init__(known,pool,targets,method)
        self.models=[m for m in expanded() if m.isdisjoint(x for x,y in known)]


def project(x):
    return {tuple((i,x[i]) for i in cols) for cols in combinations(range(6),4)}


def report(records):
    require(set(records)==set(map(str,SEEDS)),'fresh seeds')
    totals=defaultdict(Counter)
    logs=[]
    for s in SEEDS:
        t,known,outer,inner,test,label=make(s)
        p,shared=native_answers(records[str(s)],t,known)
        c=Random(s).sample(range(6),6)[2]
        for law in (*LAWS,'outside'):
            def answer(x):
                if law=='outside':return label(x,'whole' if x[c] else 'stable')
                return label(x,law)
            truth=list(map(answer,test))
            for method in ('original','random','four','split'):
                pool=sorted(inner+outer)
                Random(s+98765).shuffle(pool)
                q=(Inquiry if method=='original' else Broad)(known,pool,test,
                       'split' if method in ('original','split') else 'random')
                seen=set().union(*(project(x) for x,y in known)) if method=='four' else set()
                for _ in range(4):
                    if method=='four':q.pool.sort(key=lambda x:-len(project(x)-seen))
                    x=q.choose()
                    require(x in pool and x not in test,'boundary')
                    q.observe(x,answer(x))
                    if method=='four':seen.update(project(x))
                logs.append([s,law,method,q.log,q.predict(p),q.predict()])
                for arm,out in [('joint',q.predict(p)),('direct',q.predict())]:
                    totals[law+'/'+method+'/'+arm].update(outcome(out,truth,shared))
    return dict(counts=totals),logs


if __name__=='__main__':
    rev='--reverse' in sys.argv[4:]
    with parents(sys.argv[2:4]) as roots:
        sys.path[:0]=[str(roots[k]) for k in ('zero','vincent')]
        data={str(s):run(None,[make(s)[0]],rev) for s in (SEEDS[::-1] if rev else SEEDS)}
    summary,logs=report(data)
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical([data,logs]),mtime=0))
    print(json.dumps(summary,indent=2,sort_keys=True))
