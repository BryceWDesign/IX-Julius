"""Finite exception models and query choice. No world generator imports."""
from itertools import combinations,product
from functools import lru_cache
from .core import require,normalize

PAIRS=list(combinations(range(6),2))
TRIPLES=list(combinations(range(6),3))
POINTS=frozenset(product((0,1),repeat=6))
METHODS=('random','coverage','split')


@lru_cache(1)
def masks():
    result={frozenset()}
    for (a,b),(c,d) in combinations(PAIRS,2):
        if len({a,b,c,d})!=4:continue
        for m,n in product(range(2),repeat=2):
            region=frozenset(x for x in POINTS if x[a]^x[b]==m and x[c]^x[d]==n)
            result.add(region)
            for i in set(range(6))-{a,b,c,d}:
                for v in range(2):result.add(frozenset(x for x in region if x[i]==v))
    return frozenset(result)


def features(x):
    return {(i,j,k,x[i],x[j],x[k]) for i,j,k in TRIPLES}


class Inquiry:
    def __init__(self,known,pool,targets,method):
        require(method in METHODS,'policy')
        self.method=method
        self.pool=[normalize('bits',x) for x in pool]
        self.targets=tuple(normalize('bits',x) for x in targets)
        rows=[(normalize('bits',x),y) for x,y in known]
        points=[x for x,y in rows]
        all_x=points+self.pool+list(self.targets)
        require(len(set(all_x))==len(all_x),'overlap')
        require(all(type(y) is int and y in (0,1) for x,y in rows),'binary')
        bases=[p for p in PAIRS if all(x[p[0]]^x[p[1]]==y for x,y in rows)]
        require(len(bases)==1,'unique base required')
        self.a,self.b=bases[0]
        self.models=[m for m in masks() if m.isdisjoint(points)]
        self.cover=set().union(*(features(x) for x in points))
        self.pending=None
        self.log=[]

    def base(self,x):return x[self.a]^x[self.b]

    def choose(self):
        require(self.pending is None and self.pool and len(self.log)<4,'unavailable')
        def value(x):
            if self.method=='random':return 0
            if self.method=='coverage':return len(features(x)-self.cover)
            n=sum(x in m for m in self.models)
            return min(n,len(self.models)-n)
        self.pending=max(self.pool,key=value)
        return self.pending

    def observe(self,x,y):
        require(self.pending is not None and x==self.pending,'unsolicited observation')
        require(type(y) is int and y in (0,1),'label')
        change=y^self.base(x)
        self.models=[m for m in self.models if (x in m)==change]
        self.log.append((x,y,change,len(self.models)))
        self.cover.update(features(x))
        self.pool.remove(x)
        self.pending=None

    def predict(self,native=None):
        require(self.pending is None,'pending')
        if native is not None:
            require(len(native)==len(self.targets) and all(v is None or
                    (type(v) is int and v in (0,1)) for v in native),'native')
        out=[]
        for i,x in enumerate(self.targets):
            values={int(x in m) for m in self.models}
            bit=self.base(x) if native is None else native[i]
            out.append(bit^next(iter(values)) if len(values)==1 and bit==self.base(x) else None)
        return out
