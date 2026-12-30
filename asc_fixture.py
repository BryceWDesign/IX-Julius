"""Independent, deterministic local research corpora; no learner hypotheses imported."""
from itertools import product
from random import Random
import argparse
import json


def fixture(seed, *, adverse=False):
    rng=Random(seed)
    sources={}

    def partition(kind,inputs,fn):
        inputs=list(inputs);rng.shuffle(inputs)
        rows=[[x,fn(x)] for x in inputs[:44]]
        return {'kind':kind,'known':rows[:6],'pool':rows[6:28],
                'audit':rows[28:36],'holdout':rows[36:44]}

    a=rng.choice((-3,-2,2,3)); b=rng.choice((-2,-1,1,2))
    u=[[i] for i in range(-35,36)]
    sources['scalar-affine']=partition('numeric',u,lambda x:a*x[0]+b)
    sources['scalar-offset']=partition('numeric',u,lambda x:x[0]+1)
    sources['scalar-reflection']=partition('numeric',u,lambda x:-x[0])
    sources['scalar-absolute']=partition('numeric',u,lambda x:abs(x[0])+2)
    pairs=[list(x) for x in product(range(-6,7),repeat=2)]
    sources['two-input-relation']=partition('numeric',pairs,lambda x:x[0]*x[0]+x[1])
    # Deliberately beyond the bounded two-operation arithmetic grammar.
    sources['nonlinear-limit']=partition('numeric',u,lambda x:x[0]**3+x[0])

    grids=[]; seen=set()
    while len(grids)<50:
        h,w=rng.choice(((2,3),(3,2),(3,3)))
        x=[[rng.randrange(4) for _ in range(w)] for _ in range(h)]
        key=tuple(map(tuple,x))
        if key not in seen:seen.add(key);grids.append(x)
    def rotate_swap(x):
        return [[2 if c==1 else 1 if c==2 else c for c in row] for row in zip(*x[::-1])]
    sources['grid-turn-color']=partition('grid',grids,rotate_swap)
    sources['grid-reflection']=partition('grid',grids,lambda x:[list(reversed(row)) for row in x])
    sources['grid-unmodeled']=partition('grid',grids,lambda x:
        [[(c+sum(x[i]))%4 for c in row] for i,row in enumerate(x)])

    categorical=[{'surface':a,'shape':b,'size':c} for a,b,c in
                 product(('rough','smooth','grainy','glossy'),('round','square','flat','long'),('small','large','medium'))]
    sources['material-concept']=partition('concept',categorical,lambda x:
        'glow' if x['surface'] in ('rough','grainy') else 'dark')
    sources['shape-concept']=partition('concept',categorical,lambda x:
        'pass' if x['shape'] in ('round','long') else 'block')

    if adverse:
        # Externally changed holdout: training/audit do not expose the hidden shift.
        for row in sources['scalar-offset']['holdout']:
            row[1]+=7
    return {'sources':sources}


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--seed',type=int,default=20261229)
    p.add_argument('--adverse',action='store_true')
    a=p.parse_args()
    print(json.dumps(fixture(a.seed,adverse=a.adverse),indent=2,sort_keys=True))
