import json,random
from collections import defaultdict,Counter
from fresh6 import FRESH
from score6 import load,independent_regions,validate,tally,gate
from worlds6 import generate,LAYOUTS,WORLDS
from julius.core import require

def stats(rows):
    require([(r['seed'],r['layout']) for r in rows]==[(s,l) for s in FRESH for l in LAYOUTS],'fresh inventory')
    regions=independent_regions()
    simulated=defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
    ties=defaultdict(lambda:defaultdict(Counter))
    for r in rows:
        validate(r,regions)
        seed,layout=r['seed'],r['layout']
        common,_,truth=generate(seed,layout)
        targets=common['target']
        pool=common['pool']
        weights={}
        outcomes={}
        for j,x in enumerate(pool):
            dist=[sum(a!=b for a,b in zip(x,t)) for t in targets]
            s=r['plan']['challenge']['scores'][j]
            require(tuple(s['x'])==x,'rank order')
            weights[x]=dict(neighbors=dist.count(1),kernel=sum(2**(6-d) for d in dist),
                            julius=(s['impact'],s['relevant']))
            outcomes[x]={}
            for w in WORLDS:
                block=truth(x,w)!=truth(x,'stable')
                wrong=sum(truth(t,w)!=truth(t,'stable') for t in targets)
                outcomes[x][w]=Counter(withdrawals=int(block),withheld=8*int(block),
                    wrong=0 if block else wrong,correct=0 if block else 8-wrong)
                simulated[seed]['uniform_sum'][w].update(outcomes[x][w])
        for repeat in range(33):
            order=pool[:]
            if repeat:random.Random(seed*10000+LAYOUTS.index(layout)*100+repeat).shuffle(order)
            for arm in ('julius','neighbors','kernel'):
                x=max(order,key=lambda x:weights[x][arm])
                if not repeat and arm=='julius':
                    require(tuple(r['plan']['picks']['julius'])==x,'primary rank')
                for w in WORLDS:
                    if repeat:ties[arm][w].update(outcomes[x][w])
                    else:simulated[seed][arm][w].update(outcomes[x][w])
    def aggregate(drop=None):
        a=tally([r for r in rows if r['seed']!=drop])
        for k in ('julius','neighbors','kernel','uniform_sum'):
            table={w:sum((simulated[s][k][w] for s in FRESH if s!=drop),Counter()) for w in WORLDS}
            if k=='julius':require(a[k]==table,'live mismatch')
            else:a[k]=table
        u=a.pop('uniform_sum')
        return a,{w:{k:v/12 for k,v in b.items()} for w,b in u.items()}
    a,u=aggregate()
    return dict(scores=a,uniform=u,gate=gate(a),leave_one_out={s:gate(aggregate(s)[0]) for s in FRESH},
                tie_mean={k:{w:{v:n/32 for v,n in b.items()} for w,b in t.items()} for k,t in ties.items()},
                by_layout={l:tally([r for r in rows if r['layout']==l]) for l in LAYOUTS})

if __name__=='__main__':
    import sys
    print(json.dumps(stats(load(sys.argv[1])),indent=2,sort_keys=True))
