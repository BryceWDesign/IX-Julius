"""Host keeps test labels separate from the observation channel."""
from itertools import product
from random import Random

SEEDS=range(181000,181032)
DOMAIN=list(product((0,1),repeat=6))
LAWS=('stable','whole','half','parity')


def make(seed):
    r=Random(seed)
    a,b,c,d,e,f=r.sample(range(6),6)
    m,n,k=[r.randrange(2) for _ in range(3)]
    def inside(x):return (x[c]^x[d],x[e]^x[f])==(m,n)
    def label(x,law):
        flip=inside(x) and (law=='whole' or (law=='half' and x[a]==k)
                            or (law=='parity' and x[a]^x[b]==k))
        return (x[a]^x[b])^int(flip)
    outer=[x for x in DOMAIN if not inside(x)]
    inner=[x for x in DOMAIN if inside(x)]
    r.shuffle(outer)
    r.shuffle(inner)
    known=[(x,label(x,'stable')) for x in outer[:40]]
    task=dict(train=known[:28],audit=known[28:32],target=outer[32:40]+inner)
    return task,known,outer[40:],inner[:4],inner[4:],label
