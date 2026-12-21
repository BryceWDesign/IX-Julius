"""A frozen proposal and a separate pool of explanations that may refute it."""
from itertools import combinations
from functools import lru_cache
from .investigate import Inquiry,masks
from .core import require


@lru_cache(128)
def alternatives(points):
    rivals={frozenset()}
    for region in masks():
        if len(region)!=16 or not region.isdisjoint(points):continue
        rivals.add(region)
        for i,j in combinations(range(7),2):
            part=frozenset(x for x in region if x[i]^(x[j] if j<6 else 0))
            rivals.update((part,region-part))
    return frozenset(rivals)


def consensus(models,x):
    votes={int(x in m) for m in models}
    return next(iter(votes)) if len(votes)==1 else None


def split(pool,models):
    def value(x):
        n=sum(x in m for m in models)
        return min(n,len(models)-n)
    return max(pool,key=value)


class Proposal:
    def __init__(self,known,pool,targets,read):
        q=Inquiry(known,pool,targets,'split')
        for _ in range(3):
            x=q.choose()
            q.observe(x,read(x))
        self.base=q.base
        self.pool=tuple(q.pool)
        self.targets=q.targets
        self.history=tuple(q.log)
        self.models=frozenset(q.models)
        initial=alternatives(frozenset(x for x,y in known))
        self.region=frozenset().union(*initial)
        self.rivals=frozenset(m for m in initial if all((x in m)==flip for x,_,flip,_ in self.history))
        self.pred=tuple(q.predict())
        self.checks={x:consensus(self.models,x) for x in self.pool}
        self.weights={m:sum(y is not None and y!=(self.base(x)^int(x in m))
                            for x,y in zip(self.targets,self.pred)) for m in self.rivals}

    def evaluate(self,method,read):
        require(method in ('challenge','random','region','continue','rival'),'method')
        models=self.models
        rivals=self.rivals
        pool=list(self.pool)
        veto=False
        trace=[]
        for _ in range(3):
            if method=='challenge':
                def value(x):
                    f=self.checks[x]
                    return sum(self.weights[m] for m in rivals if (x in m)!=f) if f is not None else -1
                x=max(pool,key=value)
            elif method=='region':x=next((p for p in pool if p in self.region),pool[0])
            elif method=='random':x=pool[0]
            else:x=split(pool,models if method=='continue' else rivals)
            pool.remove(x)
            y=read(x)
            require(type(y) is int and y in (0,1),'label')
            flip=y^self.base(x)
            expected=self.checks[x]
            veto=veto or (expected is not None and expected!=flip)
            rivals=frozenset(m for m in rivals if (x in m)==flip)
            if method in ('continue','rival'):
                models=(rivals if method=='rival' else frozenset(m for m in models if (x in m)==flip))
                pred=[None if (v:=consensus(models,t)) is None else self.base(t)^v for t in self.targets]
            else:
                pred=[None]*len(self.targets) if veto else list(self.pred)
            trace.append(dict(x=x,y=y,expected_flip=expected,veto=veto,pred=pred))
        return trace
