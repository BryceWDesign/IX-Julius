"""Only the host knows task relationships and expected depths."""
from itertools import product
from random import Random

SEEDS=range(151000,151012)
ORDER=('base','first','second','third','unrelated','return_second','return_third','reset')


def suite(seed):
    rng=Random(seed)
    domain=list(product(range(2),repeat=6))
    rng.shuffle(domain)
    hidden,visible=domain[:16],domain[16:]
    p,a,b,u,v,w=rng.sample(range(6),6)
    signs=[rng.randrange(2) for _ in range(6)]
    def first(x):return x[p]^((x[a]^signs[0])&(x[b]^signs[1]))
    def second(x):return x[u]^((first(x)^signs[2])&(x[v]^signs[3]))
    def third(x):return x[w]^((second(x)^signs[4])&(x[b]^signs[5]))
    def unrelated(x):return x[u]^(x[a]&x[b])
    features=(lambda x:x[p],first,second,third,unrelated,second,third,lambda x:x[u])
    units=[]
    for j,fn in enumerate(features):
        def pairs(f,n):return [(x,f(x)) for x in rng.sample(visible,n)]
        cohorts=[pairs(lambda x:fn(x)^x[q],28) for q in (a,b,v)]
        def law(x):return (fn(x)|x[a]) if j in (0,2,4,6) else (fn(x)&x[v])
        rows=pairs(law,24)
        task=dict(train=rows[:20],audit=rows[20:],target=hidden)
        units.append((cohorts,task,[law(x) for x in hidden],[fn(x) for x in sorted(domain)]))
    return units


def order(seed,shuffled):
    indices=list(range(len(ORDER)))
    if shuffled:Random(seed+500000).shuffle(indices)
    return indices
