"""Repeated numeric requests. Truth is used only by the external scorer."""
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from random import Random
import json
from run_continual import run,restore
from julius.continual import Memory

LAWS = ('contrast','signed','magnitude','energy','offset','dense')


def stream(seed,family):
    r = Random(seed)
    i,j,k,l,m,n = r.sample(range(6),6)
    def label(x):
        return int({'contrast':x[i]>x[j], 'signed':x[i]+x[j]-x[k]>=1,
                    'magnitude':abs(x[i])>abs(x[j]),
                    'energy':x[i]**2+x[j]**2>=x[k]**2+3,
                    'offset':abs(x[i])+abs(x[j])>=7,
                    'dense':x[i]-x[j]+x[k]-x[l]+x[m]>=0}[family])
    used=set()
    for _ in range(6):
        xs=[]
        while len(xs)<34:
            x=tuple(r.randint(-6,6) for _ in range(6))
            if x not in used:
                used.add(x)
                xs.append(x)
        rows=[(list(x),label(x)) for x in xs]
        yield dict(domain='numbers',train=rows[:10],audit=rows[10:14],
                   pool=rows[14:26],targets=[x for x,y in rows[26:]]),[y for x,y in rows[26:]]


def evaluate(item):
    seed,family=item
    source=f'{seed}-{family}'
    state=None
    results=[]
    for req,truth in stream(seed,family):
        result,state=run(req,source,prior=state)
        if state is None:
            raise AssertionError('consistent source rejected')
        # The fresh learner sees this request alone and the same live parent decisions.
        base=result['baseline']
        fresh=Memory(source)
        fresh.observe(req['train'])
        pairs=req['audit']+req['pool']
        values,_,_=fresh.predict([x for x,y in pairs]+req['targets'])
        passed=all(values[i]==pairs[i][1] for i in list(range(4))+[4+p for p in base['probes']])
        raw=[d['combined'] for d in base['decisions']]
        cold=[values[16+i] if passed and d['status']!='conflict' and
              all(d[key] is None for key in ('combined','direct','julius')) else d['combined']
              for i,d in enumerate(base['decisions'])]
        def score(predictions):
            return dict(Counter('held' if p is None else 'correct' if p==y else 'wrong'
                                for p,y in zip(predictions,truth,strict=True)))
        results.append(dict(stage=result['stages'],rules=result['rules'],base=score(raw),
                            cold=score(cold),hybrid=score(d['experimental'] for d in result['decisions']),
                            simple=score(d['control'] for d in result['decisions'])))
    mem=restore(state,source,999)
    if len(mem.seen)!=60 or mem.net.steps!=180:
        raise AssertionError('replay drift')
    return dict(seed=seed,family=family,results=results)


if __name__=='__main__':
    items=[(seed,name) for seed in range(50411,50415) for name in LAWS]
    with ProcessPoolExecutor(4) as pool:
        for record in pool.map(evaluate,items):
            print(json.dumps(record),flush=True)
