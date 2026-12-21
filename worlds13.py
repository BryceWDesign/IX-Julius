"""Host-only task generator. Entire input points are reserved across each suite."""
from random import Random
from itertools import product

SEEDS=range(131000,131020)
NAMES=('xor','and','or','raw_shift','new_edit')


def suite(seed):
    r=Random(seed)
    domain=list(product(range(2),repeat=6))
    r.shuffle(domain)
    hidden,visible=domain[:16],domain[16:]
    p,a,b,u,v,w=r.sample(range(6),6)
    sa,sb=r.randrange(2),r.randrange(2)
    def latent(x):return x[p]^((x[a]^sa)&(x[b]^sb))
    def different(x):return x[w]^(x[u]&x[v])
    def task(fn,n):
        points=r.sample(visible,n+4)
        def pairs(xs):return [(x,fn(x)) for x in xs]
        return dict(train=pairs(points[:n]),audit=pairs(points[n:]))
    source=[task(lambda x:x[i]^latent(x),28) for i in (u,v,w)]
    laws=[lambda x:latent(x)^x[a],lambda x:latent(x)&x[b],
          lambda x:latent(x)|x[a],lambda x:x[p]^x[b],lambda x:different(x)^x[a]]
    offers=[dict(task(fn,12),target=hidden) for fn in laws]
    return source,offers,[[fn(x) for x in hidden] for fn in laws],[latent(x) for x in sorted(domain)]
