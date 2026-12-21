from collections import defaultdict,Counter
from random import Random
import sys,json,gzip
from pathlib import Path
from julius.investigate import Inquiry,METHODS
from julius.core import canonical,fingerprint,require
from julius.referee import arbitrate
from worlds18 import make,SEEDS,LAWS
from score16 import load


def native_answers(record,t,known):
    require(record['inputs']==fingerprint([None,[t]]) and len(record['rows'])==1,'input')
    row=record['rows'][0]
    z,v=row['z'],row['v']
    require(z['admitted'] or z['preds']==[None]*24,'zero')
    require(v['audit'] or v['preds']==[None]*24,'vincent')
    p=arbitrate(z['preds'],v['preds'],[y for x,y in known[32:]])
    return p['screened'][4:],[a==b and a is not None for a,b in zip(p['zero'][4:],p['vincent'][4:])]


def outcome(pred,truth,shared):
    wrong=[v is not None and v!=y for v,y in zip(pred,truth,strict=True)]
    w=sum(wrong)
    h=pred.count(None)
    return Counter(correct=len(pred)-h-w,wrong=w,held=h,loss=6*w+h,
                   shared_errors=sum(a and b for a,b in zip(wrong,shared,strict=True)))


def score(data):
    require(set(data)==set(map(str,SEEDS)),'inventory')
    counts=defaultdict(Counter)
    costs=defaultdict(Counter)
    logs=[]
    for seed in SEEDS:
        t,known,ordinary,rare,targets,label=make(seed)
        native,shared=native_answers(data[str(seed)],t,known)
        counts['inventory'].update(shared=sum(shared),answered=len(native)-native.count(None))
        for law in LAWS:
            truth=[label(x,law) for x in targets]
            counts['native/'+law].update(outcome(native,truth,shared))
            for mode in ('open','blocked'):
                pool=sorted(ordinary+(rare if mode=='open' else []))
                Random(seed+98765).shuffle(pool)
                for method in METHODS:
                    q=Inquiry(known,pool,targets,method)
                    path=[]
                    for step in range(5):
                        if step:
                            x=q.choose()
                            require(x in pool and x not in targets,'boundary')
                            q.observe(x,label(x,law))
                        path.append([q.predict(native),q.predict()])
                        for arm,p in zip(('joint','direct'),path[-1]):
                            key='/'.join((mode,law,method,str(step),arm))
                            c=outcome(p,truth,shared)
                            counts[key].update(c)
                            counts[key].update(detected=int(any(a[2] for a in q.log)),empty=int(not q.models))
                            if mode=='open' and law!='parity' and step==4 and arm=='joint':
                                costs[seed][method]+=c['loss']
                    logs.append(dict(seed=seed,law=law,mode=mode,method=method,trace=q.log,path=path))
    margins={}
    for m in METHODS[:2]:
        gaps=[c[m]-c['split'] for c in costs.values()]
        margins[m]=dict(total=sum(gaps),minimum_drop=sum(gaps)-max(gaps))
    passed=(all(min(m.values())>0 for m in margins.values()) and
            all(counts['open/'+law+'/split/4/joint']['wrong']==0 and
                counts['blocked/'+law+'/split/4/joint']['held']==12*len(SEEDS) for law in LAWS))
    return dict(counts=counts,margins=margins,passed=passed,trace=fingerprint(logs)),logs


if __name__=='__main__':
    summary,logs=score(load(sys.argv[1]))
    with Path(sys.argv[2]).open('xb') as f:f.write(gzip.compress(canonical(logs),mtime=0))
    print(json.dumps(summary,sort_keys=True,indent=2))
