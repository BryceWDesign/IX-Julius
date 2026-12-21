"""Two-stage finite curricula. Evaluation points are excluded from every cohort."""
from random import Random
from itertools import product

SEEDS=range(141000,141016)
TASKS=('xor','and','or','shift')


def suite(seed):
    r=Random(seed)
    domain=list(product(range(2),repeat=6))
    r.shuffle(domain)
    hidden,visible=domain[:16],domain[16:]
    p,a,b,u,v,w=r.sample(range(6),6)
    i,j,k,h=[r.randrange(2) for _ in range(4)]
    def first(x):return x[p]^((x[a]^i)&(x[b]^j))
    def second(x):return x[u]^((first(x)^k)&(x[v]^h))
    def cohort(fn,n):
        points=r.sample(visible,n+4)
        return dict(train=[(x,fn(x)) for x in points[:n]],audit=[(x,fn(x)) for x in points[n:]])
    def block(fn):
        return [cohort(lambda x:fn(x)^x[c],28) for c in (a,b,w)]
    sources=[block(first),block(second)]
    laws=[lambda x:second(x)^x[v],lambda x:second(x)&x[w],
          lambda x:second(x)|x[a],lambda x:x[p]^x[u]]
    tasks=[dict(cohort(fn,16),target=hidden) for fn in laws]
    return sources,tasks,([fn(x) for x in sorted(domain)] for fn in (first,second,*laws))
