"""Input-separated synthetic population-size, selection and all-group controls."""
import argparse
from itertools import product
from random import Random
from time import perf_counter
import json
from julius.bundled import infer
from julius.interactions import Readout,basis
from run_population import frozen,admission,validate

ARMS=((999,8,'recruit'),(22000,8,'recruit'),(22000,8,'fixed'),(22000,8,'full'))


def cases():
    for seed in (71021,71039):
        for family in ('parity','selector','threshold','random'):
            rng=Random(seed)
            xs=list(product((0,1),repeat=6))
            rng.shuffle(xs)
            a,b,c,d,e,f=rng.sample(range(6),6)
            if family=='parity':fn=lambda x:x[a]^x[b]^x[c]
            elif family=='selector':fn=lambda x:x[b] if x[a] else x[c]^x[d]
            elif family=='threshold':fn=lambda x:int(2*x[a]+x[b]+x[c]-x[d]+x[e]>=2)
            else:
                labels={x:rng.randrange(2) for x in xs}
                fn=labels.__getitem__
            pairs=lambda rows:[[list(x),fn(x)] for x in rows]
            yield f'bits/{family}/{seed}',dict(domain='bits',train=pairs(xs[:40]),
                audit=pairs(xs[40:44]),pool=pairs(xs[44:56]),targets=[list(x) for x in xs[56:]]),[fn(x) for x in xs[56:]]
    for seed in (81203,81221):
        for family in ('linear','interaction'):
            rng=Random(seed)
            xs=[]
            while len(xs)<34:
                x=tuple(rng.randrange(-6,7) for _ in range(6))
                if x not in xs:xs.append(x)
            a,b,c,d,e,f=rng.sample(range(6),6)
            fn=(lambda x:int(2*x[a]+x[b]-x[c]>=1)) if family=='linear' else (
                lambda x:int(x[a]*x[b]+x[c]*x[d]-x[e]>=0))
            pairs=lambda rows:[[list(x),fn(x)] for x in rows]
            yield f'numbers/{family}/{seed}',dict(domain='numbers',train=pairs(xs[:10]),
                audit=pairs(xs[10:14]),pool=pairs(xs[14:26]),targets=[list(x) for x in xs[26:]]),[fn(x) for x in xs[26:]]


def metrics(pred, truth):
    return dict(correct=sum(a==b for a,b in zip(pred,truth,strict=True)),
                wrong=sum(a is not None and a!=b for a,b in zip(pred,truth,strict=True)),
                withheld=sum(a is None for a in pred))


def evaluate(name,req,truth):
    validate(req)
    base=infer(req)
    n=len(req['targets'])
    results={}
    for size,groups,strategy in ARMS:
        start=perf_counter()
        f=frozen(req,size,groups,strategy)
        gate=admission(req,f,base)
        elapsed=perf_counter()-start
        key=f'{size}-{strategy}'
        results[key]=dict(frozen=f,gate=gate,seconds=elapsed,
            raw=metrics([None if v==.5 else int(v>=.5) for v in f['scores'][-n:]],truth),
            integrated=metrics([r['experimental'] for r in gate['decisions']],truth),
            new_fills=metrics([r['neural'] if r['eligible'] else None for r in gate['decisions']],truth))
    if req['domain']=='bits':
        head=Readout([basis(x) for x,y in req['train']],[y for x,y in req['train']])
        scores=[head.score(basis(x)) for x in req['targets']]
        results['basis-raw']=metrics([None if v==.5 else int(v>=.5) for v in scores],truth)
    return dict(case=name,request=req,truth=truth,baseline=base,
                baseline_metrics=metrics([d['combined'] for d in base['decisions']],truth),arms=results)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--domain',choices=('bits','numbers'))
    args=parser.parse_args()
    for name,req,truth in cases():
        if args.domain and not name.startswith(args.domain+'/'):continue
        print(json.dumps(evaluate(name,req,truth),sort_keys=True),flush=True)


if __name__=='__main__':main()
