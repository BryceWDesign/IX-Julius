"""New six-bit geometries with shuffled roles and independently positioned decoys."""
from random import Random
from itertools import product
from julius.core import require

SEEDS=range(71000,71020)
LAYOUTS=('relations','chain','shell','diffuse')
WORLDS=('stable','regional','harmless','isolated')

def generate(seed,layout):
    rng=Random(seed*41+LAYOUTS.index(layout))
    rows=list(product(range(2),repeat=6))
    rng.shuffle(rows)
    center=rows[0]
    def dist(x,y):return sum(a!=b for a,b in zip(x,y))
    if layout=='relations':
        p=rng.sample(range(6),6)
        active=[x for x in rows if all(x[a]^x[b]==center[a]^center[b] for a,b in zip(p[::2],p[1::2]))]
    elif layout=='chain':
        active=[center]
        while len(active)<7:
            frontier=[x for x in rows if x not in active and dist(x,active[-1])==1]
            if not frontier:frontier=[x for x in rows if x not in active and any(dist(x,v)==1 for v in active)]
            active.append(rng.choice(frontier))
    elif layout=='shell':
        active=[x for x in rows if dist(x,center)==2][:6]
    else:active=rows[:5]
    rng.shuffle(active)
    remaining=[x for x in rows if x not in active]
    anchor=rng.choice(remaining)
    decoy=sorted(remaining,key=lambda x:dist(x,anchor))[:5]
    free=[x for x in remaining if x not in decoy]
    rng.shuffle(free)
    train,audit=free[:40],free[40:44]
    pool=active[:2]+decoy+free[44:49]
    target=active[2:]+free[49:]
    rng.shuffle(pool)
    rng.shuffle(target)
    require(len(target)==8 and len(pool)==12 and len(set(train+audit+pool+target))==64,'partition')
    a,b,c=rng.sample(range(3),3)
    j=rng.randrange(3,6)
    invert=rng.randrange(2)
    def first(x):return x[a]^x[b]^invert
    def base(x):return first(x)^x[j]
    def truth(x,w):
        require(w in WORLDS,'world')
        return base(x)^int((w=='regional' and x in active) or (w=='harmless' and x in decoy)
                            or (w=='isolated' and x==target[0]))
    known=lambda xs:[[x,base(x)] for x in xs]
    prior=[[x,first(x)] for x in sorted(product(range(2),repeat=3),key=lambda v:v[c])]
    return dict(train=known(train),audit=known(audit),pool=pool,target=target),dict(source=prior[:6],validation=prior[6:]),truth
