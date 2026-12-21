"""Synthetic source and transfer data with disjoint full input points."""
from random import Random
from itertools import product

SEEDS=range(161000,161016)
KINDS=('novel','familiar','unrelated','corrupt')


def suite(seed,kind):
    r=Random(seed)
    domain=list(product(range(2),repeat=6))
    r.shuffle(domain)
    hidden,visible=domain[:16],domain[16:]
    p,a,b,c,u,v=r.sample(range(6),6)
    ones=set(r.sample(range(16),(5,7,9,11)[seed%4]))
    def hidden_bit(x):return int((8*x[p]+4*x[a]+2*x[b]+x[c]) in ones)
    def old(x):return x[p]^(x[a]&x[b])
    fn=old if kind=='familiar' else hidden_bit
    def make(law,n):
        points=r.sample(visible,n+4)
        pairs=[(x,law(x)) for x in points]
        return dict(train=pairs[:n],audit=pairs[n:])
    source=[make(lambda x:fn(x)^x[j],28) for j in (a,b,c)]
    if kind=='unrelated':
        source[2]=dict(train=[(x,x[u]^x[v]) for x,_ in source[2]['train']],
                       audit=[(x,x[u]^x[v]) for x,_ in source[2]['audit']])
    if kind=='corrupt':
        x,y=source[1]['audit'][0]
        source[1]['audit'][0]=(x,1-y)
    r.shuffle(source)
    laws=[lambda x:fn(x)&x[u],lambda x:fn(x)|x[v],lambda x:x[p]^x[c]]
    offers=[dict(make(law,20),target=hidden) for law in laws]
    def truth():return [[f(x) for x in sorted(domain)] for f in (fn,*laws)]
    return source,offers,truth
