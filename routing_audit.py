"""Time complete calls including native inference, alternating method order."""
from itertools import product
from random import Random
from collections import Counter
import json
from time import perf_counter
from run_select import run as original
from run_route import run
from julius.routing import export
from run_neural import checkpoint


def make(seed,domain,kind='aligned',count=None):
    r=Random(seed)
    i,j,k,l,m,n=r.sample(range(6),6)
    if kind=='shift':
        i,j,k=l,m,n
    if domain=='bits':
        xs=list(product((0,1),repeat=6))
        r.shuffle(xs)
        count=40
    else:
        count=count or 10
        xs=[]
        while len(xs)<count+24:
            x=tuple(r.randint(-6,6) for _ in range(6))
            if x not in xs and not set(x)<={0,1}:
                xs.append(x)
    def label(x):
        if kind=='noise':
            return r.randrange(2)
        if kind=='nonlinear':
            return int(x[i]*x[j]+x[k]*x[l]>0)
        return int(x[i]+x[j]-x[k]>=(1 if domain=='bits' else 2))
    pairs=[[list(x),label(x)] for x in xs]
    rows=pairs[:count]
    q=pairs[count:]
    return (dict(domain=domain,train=rows[-(40 if domain=='bits' else 10):],
                 audit=q[:4],pool=q[4:16],targets=[x for x,y in q[16:]]),
            rows,[y for x,y in q[16:]])


def outcome(result,truth):
    return dict(Counter('held' if v is None else 'correct' if v==y else 'wrong'
                        for v,y in zip(result['experimental'],truth,strict=True)))


def compare(seed,kind):
    req,rows,truth=make(seed,'numbers',kind,40)
    prior=checkpoint(dict(format='plastic-1',source='screen',rows=rows[:-10]))
    elapsed={}
    outputs={}
    for name in (['old','new'] if seed%2 else ['new','old']):
        start=perf_counter()
        fn=original if name=='old' else run
        outputs[name]=fn(req,'screen',prior)[0]
        elapsed[name]=perf_counter()-start
    a,b=outputs['old'],outputs['new']
    keys=('strategy','scores','baseline','audit_pass','experimental')
    if any(a[k]!=b[k] for k in keys) or any(a['validation'][k]!=v for k,v in b['validation'].items()):
        raise AssertionError('decision drift')
    return dict(task='timing',seed=seed,kind=kind,elapsed=elapsed,choice=b['strategy'],
                work=b['work'],counts=outcome(b,truth))


def transfer(seed,domain,kind):
    other='bits' if domain=='numbers' else 'numbers'
    donor,rows,_=make(seed,other,count=60)
    hint=export(other,rows)
    req,_,truth=make(seed,domain,kind)
    results={}
    for tag,bank in [('cold',None),('transfer',hint)]:
        result=run(req,'recipient',hint=bank)[0]
        if tag=='cold':
            base=result['baseline']
        elif result['baseline']!=base:
            raise AssertionError('native drift')
        results[tag]=dict(choice=result['strategy'],passed=result['audit_pass'],
                          counts=outcome(result,truth),work=result['work'])
    return dict(task='transfer',seed=seed,domain=domain,kind=kind,
                donors=len(rows),directions=len(hint['weights']),results=results)


if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    jobs=[(s,d,k) for s in range(872011,872017) for d in ('numbers','bits')
          for k in ('aligned','shift','noise')]
    with ProcessPoolExecutor(4) as pool:
        for f in [pool.submit(transfer,*job) for job in jobs]:
            print(json.dumps(f.result()),flush=True)
    for s in range(912110,912114):
        for k in ('aligned','nonlinear','noise'):
            print(json.dumps(compare(s,k)),flush=True)
