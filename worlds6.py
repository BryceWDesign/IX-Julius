"""Evaluator-owned family and truth. None of these identifiers enter a learner request."""
from itertools import product
import random
from julius.core import require

LAYOUTS=('triple','four','radius','scattered')
WORLDS=('stable','regional','harmless','isolated')
SEEDS=range(61000,61012)

def generate(seed,layout):
    rng=random.Random(seed)
    rows=list(product(range(2),repeat=6))
    rng.shuffle(rows)
    order=rng.sample(range(6),6)
    center=rows[0]
    def region(n,invert):
        return [x for x in rows if all(x[j]==(center[j]^invert) for j in order[:n])]
    decoy=region(3 if layout=='four' else 4,1)
    if layout in ('triple','four'):
        active=region(3 if layout=='triple' else 4,0)
    elif layout=='radius':
        active=[x for x in rows if sum(u!=v for u,v in zip(x,center))<=1]
    elif layout=='scattered':
        active=[x for x in rows if x not in decoy][:6]
    else:raise ValueError(layout)
    rest=[x for x in rows if x not in active+decoy]
    train=rest[:40]
    audit=rest[40:44]
    fill=10-len(decoy)
    pool=active[:2]+decoy+rest[44:44+fill]
    target=active[2:]+rest[44+fill:]
    rng.shuffle(pool)
    rng.shuffle(target)
    require(len(set(train+audit+pool+target))==64 and len(target)==8 and len(pool)==12,'partition')
    left,right=rng.sample(range(3),2)
    third=rng.randrange(3,6)
    invert=rng.randrange(2)
    def a(x):return x[left]^x[right]^invert
    def base(x):return a(x)^x[third]
    def truth(x,world):
        require(world in WORLDS,'world')
        return base(x)^int((world=='regional' and x in active) or
                           (world=='harmless' and x in decoy) or
                           (world=='isolated' and x==target[0]))
    src=sorted(product(range(2),repeat=3),key=lambda x:x[3-left-right])
    evidence=lambda xs,fn:[(x,fn(x)) for x in xs]
    return (dict(train=evidence(train,base),audit=evidence(audit,base),pool=pool,target=target),
            dict(source=evidence(src[:6],a),validation=evidence(src[6:],a)),truth)
