"""Host simulator only. Sources report on 24 aligned past questions and one current probe."""
from random import Random
from worlds7 import LAYOUTS,generate

JOBS=[(s,l) for s in range(91000,91016) for l in LAYOUTS]
WORLDS=('stable','regional','harmless','isolated','reversed')
PROFILES=('clean','noise','declared_copies','hidden_copies','near_copies',
          'shared_false','common_inversion','late_collusion')


def answer(truth,x,w):
    return truth(x,'stable')^1 if w=='reversed' else truth(x,w)


def panel(seed,layout,profile,y):
    # Reuse source errors across counterfactual worlds. Never send profile or seed.
    rng=Random(91*seed+LAYOUTS.index(layout))
    archive=[rng.randrange(2) for _ in range(24)]
    roles=rng.sample(range(5),5)
    streams=[[v^int(rng.randrange(8)==0) for v in archive] for _ in roles]
    noise=[int(rng.randrange(8)==0) for _ in roles]
    rows=[]
    for i,j in enumerate(roles):
        origins=['o'+str(j)]
        past=streams[j]
        error=0
        if profile=='clean':past=archive
        elif profile=='noise':error=noise[j]
        elif profile in ('declared_copies','hidden_copies','near_copies') and j<3:
            past=[1-v for v in archive]
            if profile=='declared_copies':origins=['o0']
            if profile=='near_copies':past[j]^=1
            error=1
        elif profile=='shared_false':
            origins=['o0']
            past=[1-v for v in archive]
            error=1
        elif profile=='common_inversion':error=1
        elif profile=='late_collusion' and j<3:error=1
        rows.append(dict(id='r'+str(i),origins=origins,past=past,value=y^error))
    return rows
