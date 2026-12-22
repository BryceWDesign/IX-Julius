"""Matched numeric comparison with an independently scored random-label control."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from random import Random
import json
from julius.bundled import infer
from julius.selection import select,predict
from run_plastic import policy

FAMILIES=('signed','magnitude','paired','linear','product','curved','parity','random')


def case(seed,family):
    rng=Random(seed)
    indices=rng.sample(range(6),6)
    l,r=[set(rng.sample(range(-6,7),6)) for _ in range(2)]
    points=[]
    seen=set()
    while len(points)<108:
        x=tuple(rng.randint(-6,6) for _ in range(6))
        pair=x[indices[0]],x[indices[1]]
        if pair not in seen:
            seen.add(pair)
            points.append(list(x))
    def label(x):
        a,b,c,d,e,f=[x[i] for i in indices]
        return int(dict(signed=a+b-c>=1,magnitude=abs(a)-abs(b)>=2,
                        paired=(a in l)==(b in r),linear=3*a-b+2*c>=0,
                        product=a*b+c*d>0,curved=a*b+c*c-abs(d)>10,
                        parity=(a>0)^(b>0)^(c>0),random=rng.randrange(2))[family])
    examples=[[x,label(x)] for x in points]
    rows=examples[:60]
    req=dict(domain='numbers',train=rows[-10:],audit=examples[60:64],
             pool=examples[64:76],targets=points[76:84])
    return rows,req,points[60:],[y for x,y in examples[76:]]


def evaluate(key):
    seed,family=key
    train,req,inputs,truth=case(seed,family)
    chosen,tally=select(train)
    predictions=predict(sorted(train),inputs,999)
    predictions['abstain']=[0.]*len(inputs)
    predictions['selected']=predictions[chosen]
    base=infer(req)
    results={}
    def count(values,labels):
        return dict(Counter('held' if v is None else 'correct' if v==y else 'wrong'
                            for v,y in zip(values,labels,strict=True)))
    for name,scores in predictions.items():
        ok,answers=policy(base,req,scores[:24])
        raw=[int(s>0) if abs(s)>=.45 else None for s in scores[16:]]
        results[name]=dict(guarded=count(answers,truth[:8]),passed=ok,
                           validation_free=count(raw,truth))
    return dict(seed=seed,family=family,choice=chosen,cv=tally,results=results)


if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool:
        for row in pool.map(evaluate,[(s,f) for s in range(720031,720036) for f in FAMILIES]):
            print(json.dumps(row),flush=True)
