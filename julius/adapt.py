"""A bounded library of reversible programs. Only labeled source cohorts enter selection."""
from functools import lru_cache
from .core import require,fingerprint,normalize
from .reconstruct import transform,catalog,DOMAIN,training_scores

LIMIT=3
CAPACITY=6
BUDGET=3*331+CAPACITY


def encode(x,path):
    require(type(path) is tuple and len(path)<=LIMIT,'program depth')
    x=normalize('bits',x)
    for edit in path:x=transform(x,edit)
    return x


def compile_path(path):
    table=tuple(encode(x,path) for x in DOMAIN)
    require(len(set(table))==64,'collision')
    return table


def rank(errors):
    return sum(e>0 for e in errors),sum(errors)


@lru_cache(1024)
def single(data,path):
    # Score only the requested program, not its 330 extensions.
    from itertools import combinations
    errors=[]
    for cohort in data:
        rows=[(encode(x,path),y) for x,y in cohort]
        def error(a,b):
            counts=[0]*8
            for x,y in rows:counts[2*x[a]+x[b]+4*y]+=1
            return sum(min(counts[j],counts[j+4]) for j in range(4))
        errors.append(min(error(a,b) for a,b in combinations(range(6),2)))
    return rank(errors)


@lru_cache(512)
def expand(data,path):
    require(len(path)<LIMIT,'extension cap')
    scores=[training_scores(tuple((encode(x,path),y) for x,y in t)) for t in data]
    return tuple(rank(col) for col in zip(*scores))


def validate(cohorts):
    require(len(cohorts)==3,'three cohorts')
    rows=[]
    for t in cohorts:
        require(1<=len(t)<=64,'cohort size')
        group=tuple((normalize('bits',x),y) for x,y in t)
        require(len({x for x,y in group})==len(group) and
                all(type(y) is int and y in (0,1) for x,y in group),'training rows')
        rows.append(group)
    return tuple(rows)


class Selector:
    def __init__(self,mode='adaptive'):
        require(mode in ('adaptive','direct','single','last','reuse'),'mode')
        self.mode=mode
        self._bank=[]
        self._head=fingerprint(['selector',mode])

    def decide(self,cohorts):
        data=validate(cohorts)
        bank=tuple(self._bank)
        ranks={p:single(data,p) for p in bank}
        receipts=[]
        def scan(parent):
            values=expand(data,parent)
            receipts.append([parent,fingerprint(values)])
            for code,value in zip(catalog(),values,strict=True):
                path=parent+(code,) if code else parent
                if path in ranks:require(ranks[path]==value,'inconsistent cost')
                ranks[path]=value
        def order(p):return (ranks[p],len(p),p)
        scan(())
        if self.mode not in ('single','reuse'):
            while len(receipts)<LIMIT and min(ranks.values())!=(0,0):
                tried={q for q,_ in receipts}
                expandable=[p for p in ranks if p not in tried and len(p)<LIMIT]
                if not expandable:break
                # Prefer a confirmed prior program once before exploring from scratch.
                priority=[p for p in bank if p in expandable]
                pool=priority if len(receipts)==1 and priority else expandable
                scan(min(pool,key=order))
        best=min(ranks,key=order)
        accepted=ranks[best]==(0,0)
        path=best if accepted else ()
        if not accepted:action='fallback'
        elif not path:action='raw'
        elif path in bank:action='reuse'
        elif any(path[:len(p)]==p for p in bank):action='extend'
        else:action='new'
        if self.mode in ('adaptive','last','reuse') and path:
            if path in self._bank:self._bank.remove(path)
            self._bank.append(path)
            self._bank=self._bank[-(1 if self.mode=='last' else CAPACITY):]
        work=len(bank)+len(receipts)*len(catalog())
        require(work<=BUDGET,'budget')
        proof=dict(before=bank,selected=path,action=action,rank=ranks[best],after=tuple(self._bank),
                   scans=receipts,work=work,previous=self._head,source=fingerprint(data))
        self._head=fingerprint(proof)
        return dict(proof,head=self._head)
