"""Paired six-bit comparison with live parents, frozen features and external scoring."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from random import Random
import json
from fresh20 import batch
from julius.interactions import Readout, basis
from julius.neural import Network
from run_neural import run, extend


def unseen():
    for seed in range(723501, 723507):
        r = Random(seed)
        points = list(product((0,1), repeat=6))
        r.shuffle(points)
        i,j,k,l,m,n = r.sample(range(6), 6)
        table = r.getrandbits(64)
        laws = {
            'parity4': lambda x: x[i]^x[j]^x[k]^x[l],
            'mux': lambda x: x[j] if x[i] else x[k],
            'majority': lambda x: int(x[i]+x[j]+x[k]>=2),
            'mixed': lambda x: (x[i]&x[j])^(x[k]&x[l])^x[m],
            'threshold': lambda x: int(3*x[i]+2*x[j]+2*x[k]+x[l]+x[m]+x[n]>=5),
            'random': lambda x: (table >> int(''.join(map(str,x)),2)) & 1,
        }
        for family,f in laws.items():
            rows = [(x,f(x)) for x in points[:56]]
            request = dict(domain='bits',train=rows[:40],audit=rows[40:44],
                           pool=rows[44:],targets=points[56:])
            yield f'fresh/{family}/{seed}', json.loads(json.dumps(request)), list(map(f,points[56:]))


def evaluate(item):
    key, req, truth = item
    result,_ = run(req, interactions=True)
    base = result['baseline']
    train = req['train']
    check = req['audit']+[req['pool'][i] for i in base['probes']]
    inputs = [x for x,y in check]+req['targets']
    rows = {}
    def score(name, predictions):
        rows[name] = dict(Counter('held' if v is None else 'correct' if v == y else 'wrong'
                                  for v,y in zip(predictions,truth,strict=True)))
    original = [d['combined'] for d in base['decisions']]
    score('baseline',original)
    score('hybrid',[d['experimental'] for d in result['decisions']])
    score('hybrid_raw',[int(d['score']>=.5) for d in result['decisions']])
    def compare(name, predict, valid=True):
        values = list(map(predict,inputs))
        ok = valid and all(int(p>=.5)==y for p,(_,y) in zip(values,check))
        tail = values[len(check):]
        score(name+'_raw',[int(p>=.5) for p in tail])
        score(name,[int(p>=.5) if ok and d['eligible'] and abs(p-.5)>=.10 else v
                    for p,d,v in zip(tail,result['decisions'],original,strict=True)])
    simple = Readout([basis(x) for x,y in train],[y for x,y in train])
    compare('basis',lambda x:simple.score(basis(x)),simple.consistent)
    old = Network()
    extend(old,train,True)
    compare('previous',old.step)
    return dict(case=key,counts=rows)


if __name__=='__main__':
    cases = [t for t in batch() if t[1]['domain']=='bits'] + list(unseen())
    with ProcessPoolExecutor(4) as pool:
        for row in pool.map(evaluate,cases):
            print(json.dumps(row),flush=True)
