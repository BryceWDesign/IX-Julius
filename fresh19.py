from random import Random
from collections import defaultdict,Counter
from pathlib import Path
import sys,gzip,json
from julius.challenger import Proposal,consensus,split
from julius.core import require,canonical
from julius.live import parents
from study17 import run
from worlds19 import make,LAWS
from score18 import native_answers,outcome

FRESH=range(192000,192048)


def check(q,read):
    pool=list(q.pool)
    models=q.rivals
    history=[]
    for _ in range(2):
        x=split(pool,models)
        pool.remove(x)
        y=read(x)
        history.append((x,y))
        models=[m for m in models if (x in m)==(q.base(x)^y)]
    def forecast(ms):
        return [None if (v:=consensus(ms,x)) is None else q.base(x)^v for x in q.targets]
    frozen=forecast(models)
    selected=next((x for x in pool if x in q.region and consensus(models,x)!=None),pool[0])
    results={'five':frozen}
    for method,x in [('uniform',pool[0]),('confirm',selected)]:
        expected=consensus(models,x)
        y=read(x)
        history.append((x,y))
        results[method]=frozen if expected==y^q.base(x) and (method=='uniform' or x in q.region) else [None]*len(frozen)
        if method=='confirm':
            results['refit']=forecast([m for m in models if (x in m)==(q.base(x)^y)])
    return results,history


def report(records):
    require(set(records)==set(map(str,FRESH)),'inventory')
    counts=defaultdict(Counter)
    traces=[]
    for seed in FRESH:
        task,known,ordinary,hidden,test,law=make(seed)
        native,shared=native_answers(records[str(seed)],task,known)
        pool=sorted(ordinary+hidden)
        Random(seed+55555).shuffle(pool)
        for name in LAWS:
            def read(x):
                require(x in pool and x not in test,'boundary')
                return law(x,name)
            q=Proposal(known,pool,test,read)
            pred,history=check(q,read)
            runs={m:q.evaluate(m,read) for m in ('challenge','region','rival')}
            pred.update({m:r[-1]['pred'] for m,r in runs.items()})
            require(pred['five']==runs['rival'][1]['pred'],'matched fit')
            traces.append([seed,name,q.history,history,runs,pred])
            truth=[law(x,name) for x in test]
            for m,values in pred.items():
                c=outcome(values,truth,shared[4:])
                for group in ('all',name):
                    counts[group+'/'+m].update(c)
                if m=='confirm':
                    gated=[y if a==q.base(x) else None for a,x,y in zip(native[4:],test,values,strict=True)]
                    counts['all/native_confirm'].update(outcome(gated,truth,shared[4:]))
    return counts,traces


if __name__=='__main__':
    rev='--reverse' in sys.argv[4:]
    with parents(sys.argv[2:4]) as roots:
        sys.path[:0]=[str(roots[k]) for k in ('zero','vincent')]
        data={str(s):run(None,[make(s)[0]],rev) for s in (FRESH[::-1] if rev else FRESH)}
    summary,logs=report(data)
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical([data,logs]),mtime=0))
    print(json.dumps(summary,indent=2,sort_keys=True))
