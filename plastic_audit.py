"""Paired ablation on synthetic problems. No solver receives target labels."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from random import Random
from time import perf_counter
import json
from julius.plastic import Plastic, Ridge
from julius.bundled import infer
from run_plastic import policy

FAMILIES = ('linear','product','radius','curved','parity','random')


def case(seed,family):
    rng=Random(seed)
    i,j,k,l,m,n=rng.sample(range(6),6)
    points=[]
    while len(points)<104:
        x=tuple(rng.randint(-6,6) for _ in range(6))
        if x not in points:
            points.append(x)
    def label(x):
        a,b,c,d,e,f=(x[z] for z in (i,j,k,l,m,n))
        return int({'linear':2*a-b+c>=0, 'product':a*b+c*d>=0,
                    'radius':a*a+b*b+c*c>=42,
                    'curved':a*b+c*c-2*abs(d)+e>=8,
                    'parity':(a>0)^(b>0)^(c>0),'random':rng.randrange(2)}[family])
    dataset=[[list(x),label(x)] for x in points]
    train=dataset[:40]
    req=dict(domain='numbers',train=train[-10:],audit=dataset[40:44],
             pool=dataset[44:56],targets=[x for x,y in dataset[56:64]])
    return train,req,[x for x,y in dataset[40:]],[y for x,y in dataset[56:]]


def simple(x,quadratic):
    v=[z/6 for z in x]
    return v+[a*b for i,a in enumerate(v) for b in v[i:]] if quadratic else v


def evaluate(key):
    seed,family=key
    train,req,inputs,truth=case(seed,family)
    records={}
    outputs={}
    for name in ('linear','quadratic','frozen32','trained32','frozen999','trained999'):
        start=perf_counter()
        if name in ('linear','quadratic'):
            transform=lambda x:simple(x,name=='quadratic')
            ridge=Ridge([transform(x) for x,y in train],[2*y-1 for x,y in train])
            scores=[ridge.score(transform(x)) for x in inputs]
        else:
            size=32 if name.endswith('32') else 999
            model=Plastic(train,size=size,train=name.startswith('trained'))
            scores=list(map(model.score,inputs))
        outputs[name]=scores
        records[name]=dict(seconds=perf_counter()-start)
    base=infer(req)
    def count(values):
        return dict(Counter('held' if p is None else 'correct' if p==y else 'wrong'
                            for p,y in zip(values,truth[:8],strict=True)))
    for name,scores in outputs.items():
        passed,answers=policy(base,req,scores[:24])
        records[name].update(guarded=count(answers),passed=passed,
           predictions=[int(s>=0) for s in scores[16:]],
           correct=sum(int(s>=0)==y for s,y in zip(scores[16:],truth,strict=True)))
    return dict(seed=seed,family=family,truth=truth,models=records,
                baseline=count(d['combined'] for d in base['decisions']))


if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool:
        for row in pool.map(evaluate,[(seed,f) for seed in range(691101,691107) for f in FAMILIES]):
            print(json.dumps(row),flush=True)
