"""Fixed paired-feature evaluation. Target pairs are withheld across the entire stream."""
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from itertools import product
from random import Random
import json
from run_discover import run
from julius.factors import Discovery


def stream(seed):
    r = Random(seed)
    i,j = sorted(r.sample(range(6),2))
    left,right = [set(r.sample(range(-6,7),6)) for _ in range(2)]
    pairs = list(product(range(-6,7),repeat=2))
    r.shuffle(pairs)
    seen = set()
    def row(pair):
        a,b = pair
        while True:
            x = [r.randint(-6,6) for _ in range(6)]
            x[i],x[j] = a,b
            if tuple(x) not in seen:
                seen.add(tuple(x))
                return [x,int((a in left)==(b in right))]
    for n in range(5):
        train = [row(p) for p in pairs[n*10:n*10+10]]
        other = [row(p) for p in r.sample(pairs[90:],16)]
        targets = [row(p) for p in pairs[50+n*8:58+n*8]]
        yield dict(domain='numbers',train=train,audit=other[:4],pool=other[4:],
                   targets=[x for x,y in targets]),[y for x,y in targets],(i,j)


def score(values,truth):
    return dict(Counter('held' if p is None else 'correct' if p==y else 'wrong'
                        for p,y in zip(values,truth,strict=True)))


def evaluate(seed):
    prior = None
    out = []
    train = []
    for req,truth,pair in stream(seed):
        result,prior = run(req,str(seed),prior=prior)
        if prior is None:
            raise AssertionError('unexpected rejection')
        train.extend(req['train'])
        mem = Discovery('fresh')
        mem.observe(req['train'])
        # Fresh comparison bypasses the minimum history gate, but not the check labels.
        from julius.factors import PairHead
        data = req['audit']+req['pool']
        inputs = [x for x,y in data]+req['targets']
        cold,_ = PairHead(mem.net,mem.seen).predict(mem.net,inputs)
        checks = list(range(4))+[4+p for p in result['baseline']['probes']]
        ok = all(cold[k]==data[k][1] for k in checks)
        base = result['baseline']['decisions']
        new = [cold[16+k] if ok and d['status']!='conflict' and all(
            d[s] is None for s in ('combined','julius','direct')) else d['combined']
            for k,d in enumerate(base)]
        counts = {k:score((x[k] for x in result['decisions']),truth)
                  for k in ('neural','graph','raw','threshold','experimental')}
        counts['base'] = score((d['combined'] for d in base),truth)
        counts['fresh'] = score(new,truth)
        def nearest(x):
            rows = sorted(train,key=lambda row:sum((u-v)**2 for u,v in zip(row[0],x)))
            return int(sum(y for _,y in rows[:3])>=2)
        counts['nearest_forced'] = score(map(nearest,req['targets']),truth)
        out.append(dict(rows=result['rows'],counts=counts,thresholds=result['threshold_count'],
                        identified=result['pairs']==[pair],active=len(result['pairs'])))
    return dict(seed=seed,results=out)


if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool:
        for row in pool.map(evaluate,range(738120,738136)):
            print(json.dumps(row),flush=True)
