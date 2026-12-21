import sys,json,gzip
from pathlib import Path
from collections import Counter,defaultdict
from julius.live import parents
from julius.core import canonical,require
from julius.repair import Repair
from julius.publication import release
from study12 import setup,case
from score12 import MAIN,episode
from worlds7 import LAYOUTS

FRESH=[(s,l) for s in range(122000,122008) for l in LAYOUTS]


def check(records):
    require([(r['seed'],r['layout']) for r in records]==FRESH,'holdout inventory')
    results=defaultdict(lambda:defaultdict(Counter))
    for r in records:
        s,l=r['seed'],r['layout']
        d,_,scope,law=setup(s,l)
        require(canonical(r)==canonical(case(s,l,r)),'native data')
        for name,profile in MAIN.items():
            log,labels=episode(r,name,profile)
            def entry(code):
                known=[[list(x),law(x,code)] for x,y in d['train']+d['audit']]
                return next(a for a in r['fits'].values() if a['data']==known)
            rule,source,bad,early=profile
            tx=Repair(scope,d['pool']+d['target'],entry(0))
            for i,event in enumerate(log['events'][1:]):
                if i==0:tx.stage(entry(rule^bad),event[4])
                if i==1:tx.review(event[4])
                if i==2:tx.recover(entry(rule),event[4])
                require(tx.head==log['heads'][i+1],'holdout state')
                for mode in ('immediate','delay_trial','delay_all'):
                    out=release(tx,tx.head,mode)
                    wait=i==0 and (mode=='delay_all' or mode=='delay_trial' and event[2]=='provisional')
                    require(out==([None]*8 if wait else log['forecasts']['guarded'][i]),'release drift')
                    for group,weight in [('uniform',1),('infrequent',1 if bad else 19),(name,1)]:
                        c=results[group][mode]
                        for v,y in zip(out,labels,strict=True):
                            c['held' if v is None else 'correct' if v==y else 'wrong']+=weight
                            c['loss']+=weight*(1 if v is None else 6*int(v!=y))
    return results


if __name__=='__main__':
    reverse='--reverse' in sys.argv[4:]
    with parents(sys.argv[2:4]) as paths:
        sys.path[:0]=[str(paths[k]) for k in ('zero','vincent')]
        data=[case(s,l) for s,l in (FRESH[::-1] if reverse else FRESH)]
    if reverse:data.reverse()
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(data),mtime=0))
    print(json.dumps(check(json.loads(canonical(data))),sort_keys=True,indent=2))
