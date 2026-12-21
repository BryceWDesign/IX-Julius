"""Fresh task suites. Compare the same 16 hidden points at two label budgets."""
from collections import Counter,defaultdict
from random import Random
from itertools import product
from pathlib import Path
import sys,gzip,json
from julius.core import canonical,require
from julius.live import parents
from julius.reconstruct import catalog,search
from julius.reuse import choose
from study13 import schedule,fit
from worlds13 import suite,NAMES
from score13 import votes

FRESH=range(132000,132010)


def tasks(s):
    source,offers,_,_=suite(s)
    # Reconstruct a new draw of the training cohorts from the same hidden laws.
    r=Random(s)
    xs=list(product(range(2),repeat=6))
    r.shuffle(xs)
    p,a,b,u,v,w=r.sample(range(6),6)
    i,j=r.randrange(2),r.randrange(2)
    def z(x):return x[p]^((x[a]^i)&(x[b]^j))
    laws=(lambda x:z(x)^x[a],lambda x:z(x)&x[b],lambda x:z(x)|x[a],
          lambda x:x[p]^x[b],lambda x:x[w]^(x[u]&x[v])^x[a])
    jobs=[]
    for name,fn in zip(NAMES,laws):
        order=r.sample(xs[16:],36)
        pairs=[(x,fn(x)) for x in order]
        for n in (12,32):
            jobs.append((name,n,dict(train=pairs[:n],audit=pairs[-4:],target=xs[:16])))
    return source,jobs


def select_codes(offer,rep):
    train=offer['train']
    action,code=choose(train,rep)
    return action,dict(raw=(),reuse=catalog()[rep['selected']],
                       cold=catalog()[search([train])['index']],guard=code)


def trial(s,reverse):
    source,jobs=tasks(s)
    prior=[fit(t,()) for t in source]
    rep=schedule(source,prior)
    out=[]
    for name,n,offer in (jobs[::-1] if reverse else jobs):
        action,codes=select_codes(offer,rep)
        results={k:fit(offer,codes[k]) for k in (list(codes)[::-1] if reverse else codes)}
        out.append(dict(action=action,codes=codes,results=results))
    return dict(seed=s,prior=prior,rep=rep,records=out[::-1] if reverse else out)


def score(records):
    require([r['seed'] for r in records]==list(FRESH),'holdout inventory')
    totals=defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
    actions=defaultdict(Counter)
    for record in records:
        s=record['seed']
        source,jobs=tasks(s)
        rep=schedule(source,record['prior'])
        require(canonical(rep)==canonical(record['rep']),'prior')
        _,_,labels,_=suite(s)
        for (name,n,t),r in zip(jobs,record['records'],strict=True):
            action,codes=select_codes(t,rep)
            require(canonical(codes)==canonical(r['codes']) and action==r['action'],'guard')
            require(r['results']['guard']==r['results']['cold' if action=='refit' else action],'refit drift')
            require(not set(t['target']).intersection(x for x,y in t['train']+t['audit']),'leak')
            group=str(n)+('_main' if name in NAMES[:3] else '_shifts')
            actions[group][action]+=1
            for k,res in r['results'].items():
                for reader,values in votes(res).items():
                    c=Counter(correct=0,wrong=0,held=0)
                    for a,y in zip(values,labels[NAMES.index(name)],strict=True):
                        c['held' if a is None else 'correct' if a==y else 'wrong']+=1
                    c['loss']=c['held']+6*c['wrong']
                    totals[group][reader][k].update(c)
    return dict(scores=totals,actions=actions)


if __name__=='__main__':
    rev='--reverse' in sys.argv[4:]
    with parents(sys.argv[2:4]) as paths:
        sys.path[:0]=[str(paths[k]) for k in ('zero','vincent')]
        data=[trial(s,rev) for s in (list(FRESH)[::-1] if rev else FRESH)]
    if rev:data.reverse()
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(data),mtime=0))
    print(json.dumps(score(data),indent=2,sort_keys=True))
