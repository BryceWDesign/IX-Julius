"""Reversible one-coordinate changes selected from training data alone."""
from functools import lru_cache
from itertools import combinations, product
from .core import require,normalize,fingerprint

DOMAIN=tuple(product(range(2),repeat=6))
INDEX={x:i for i,x in enumerate(DOMAIN)}
IDENTITY=()


def transform(x,code):
    x=normalize('bits',x)
    if code==IDENTITY:return x
    require(type(code) is tuple and len(code)==4 and all(type(i) is int for i in code),'edit')
    p,a,b,mask=code
    require(0<=p<6 and 0<=a<b<6 and p not in (a,b) and 0<mask<16 and mask%2==0,'edit scope')
    bit=(mask>>(2*x[a]+x[b]))&1
    return x[:p]+(x[p]^bit,)+x[p+1:]


@lru_cache(None)
def catalog():
    seen=set()
    result=[]
    for p in range(6):
        for a,b in combinations([i for i in range(6) if i!=p],2):
            for m in range(2,16,2):
                code=(p,a,b,m)
                col=tuple(transform(x,code)[p] for x in DOMAIN)
                if (p,col) not in seen:
                    result.append(code)
                    seen.add((p,col))
    return (IDENTITY,*result)


@lru_cache(None)
def partitions():
    # Each partition lists the domain points falling in each table cell.
    out=[]
    for code in catalog():
        points=[transform(x,code) for x in DOMAIN]
        cols=[sum(1<<i for i,x in enumerate(points) if x[j]) for j in range(6)]
        cells=[]
        full=(1<<64)-1
        for a,b in combinations(cols,2):
            cells.append((full^(a|b),a&~b,b&~a,a&b))
        out.append(tuple(cells))
    return tuple(out)


@lru_cache(256)
def training_scores(train):
    require(1<=len(train)<=64,'cohort')
    seen=set()
    pos=neg=0
    for x,y in train:
        x=normalize('bits',x)
        require(x not in seen and type(y) is int and y in (0,1),'example')
        seen.add(x)
        if y:pos|=1<<INDEX[x]
        else:neg|=1<<INDEX[x]
    return tuple(min(sum(min((c&pos).bit_count(),(c&neg).bit_count()) for c in cells)
                     for cells in alternatives) for alternatives in partitions())


def search(cohorts):
    require(1<=len(cohorts)<=4,'search scope')
    scores=[training_scores(tuple((tuple(x),y) for x,y in cohort)) for cohort in cohorts]
    ranks=[(sum(v!=0 for v in errs),sum(errs)) for errs in zip(*scores)]
    best=min(ranks)
    i=ranks.index(best)
    return dict(index=i,rank=best,raw=ranks[0],ties=ranks.count(best),
                partitions=len(ranks)*15*len(scores),digest=fingerprint(ranks))


def learn(source,failures):
    require(len(source)==len(failures)==3 and all(type(f) is bool for f in failures),'source')
    result=search(source)
    enabled=sum(failures)>=2 and result['rank']<result['raw']
    return dict(result,enabled=enabled,selected=result['index'] if enabled else 0,
                provenance=fingerprint([source,failures]))


class Representation:
    def __init__(self,record):
        self._digest=fingerprint(record)
        self._index=record['selected']
        require(type(self._index) is int and 0<=self._index<len(catalog()),'selection')
        self.active=True

    def remove(self):
        self.active=False

    def restore(self,record):
        require(fingerprint(record)==self._digest,'different representation')
        self.active=True

    def code(self):
        return catalog()[self._index] if self.active else IDENTITY
