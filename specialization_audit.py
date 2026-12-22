"""Paired policy screen with real native proposals and a separate timing check."""
import json
from random import Random
from collections import Counter
from itertools import product
from concurrent.futures import ProcessPoolExecutor
from time import perf_counter
from statistics import median
from run_neural import run
from julius.neural import Network
from julius.interactions import Readout
from julius.specialization import sparse_batch


def cases():
    for seed in range(83211,83219):
        r = Random(seed)
        a,b,c,d,e,f = r.sample(range(6),6)
        for domain in ['bits','numbers']:
            if domain=='bits':
                xs = list(product((0,1),repeat=6))
                r.shuffle(xs)
                laws = dict(threshold=lambda x:int(3*x[a]+2*x[b]+2*x[c]+x[d]+x[e]+x[f]>=5),
                            parity=lambda x:x[a]^x[b]^x[c]^x[d],
                            mux=lambda x:x[b] if x[a] else x[c])
                n,m = 40,4
            else:
                xs = []
                while len(xs)<34:
                    x = tuple(r.randint(-6,6) for _ in range(6))
                    if x not in xs:
                        xs.append(x)
                laws = dict(sign=lambda x:int(x[a]>=0), contrast=lambda x:int(x[a]>x[b]),
                            sum=lambda x:int(sum(x)>=0))
                n,m = 10,4
            noise = {x:r.randrange(2) for x in xs}
            laws['noise'] = noise.get
            for name,fn in laws.items():
                pairs = [(x,fn(x)) for x in xs[:-8]]
                req = dict(domain=domain,train=pairs[:n],audit=pairs[n:n+m],
                           pool=pairs[n+m:],targets=xs[-8:])
                yield f'{domain}/{name}/{seed}',json.loads(json.dumps(req)),list(map(fn,xs[-8:]))


def evaluate(case):
    key,req,truth = case
    result,_ = run(req,specialize=True)
    base = result['baseline']
    rows = {}
    def count(name,values):
        rows[name] = dict(Counter('held' if v is None else 'correct' if v==y else 'wrong'
                                   for v,y in zip(values,truth,strict=True)))
    count('base',[x['combined'] for x in base['decisions']])
    count('new',[x['experimental'] for x in result['decisions']])
    if req['domain']=='bits':
        old,_=run(req,interactions=True)
        if base!=old['baseline']:
            raise RuntimeError('native drift')
        count('prior',[x['experimental'] for x in old['decisions']])
    return dict(case=key,counts=rows,mode=result['mode'],passed=result['audit_pass'])


def speed():
    for key,req,_ in list(cases())[:3]:
        net = Network(interactions=True)
        net.fit(req['train'])
        head = Readout([net.features(x) for x,y in req['train']],[y for x,y in req['train']])
        xs = list(product((0,1),repeat=6))
        ref = [head.score(net.features(x)) for x in xs]
        times = {True:[],False:[]}
        for i in range(5):
            for compact in ([True,False] if i%2 else [False,True]):
                start = perf_counter()
                vals,plan = sparse_batch(net,head,xs,compact=compact)
                times[compact].append(perf_counter()-start)
                if compact:
                    used = plan
                if vals!=ref:
                    raise RuntimeError('score mismatch')
        yield dict(case=key,full=median(times[False]),compact=median(times[True]),
                   plan=used,times=times)


if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool:
        for record in pool.map(evaluate,cases()):
            print(json.dumps(record),flush=True)
    for record in speed():
        print(json.dumps(record),flush=True)
