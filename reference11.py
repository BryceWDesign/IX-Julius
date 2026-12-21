"""Fresh sensitivity experiment on the invariance of a retained calibration input."""
import sys,json,gzip
from itertools import product
from collections import Counter,defaultdict
from pathlib import Path
from julius.core import require,canonical
from julius.live import parents
from julius.inquiry import candidates
from julius.reference import compare,select
from study11 import case,FAMILIES
from worlds7 import generate,LAYOUTS
from score10 import worlds

EXTRA=[(s,l) for s in range(112000,112008) for l in LAYOUTS]


def study(records):
    require([(r['seed'],r['layout']) for r in records]==EXTRA,'inventory')
    totals=defaultdict(lambda:defaultdict(Counter))
    logs=[]
    for rec in records:
        s,l=rec['seed'],rec['layout']
        d,_,truth=generate(s,l)
        require(canonical(case(s,l,rec))==canonical(rec),'calibration replay')
        x,known=d['train'][0]
        for f in FAMILIES:
            rows=candidates(d['pool'],d['target'],rec['base'],f)
            choices={m:select(rows,m=='chosen') for m in ('first','chosen')}
            for j,values in enumerate(worlds(d,truth,f)):
                for start,source,world in product(range(2),repeat=3):
                    for mode in ('invariant','moves','desync'):
                        def read(epoch,q):
                            channel=start^(epoch*source)
                            ref=truth(x,'stable')^channel^int(mode=='moves' and epoch and world)
                            live=values[q]^(world*epoch)^channel^int(mode=='desync' and epoch)
                            return ref,live
                        for method,q in choices.items():
                            out=compare(rows,q,known,read)
                            c=Counter(cases=1,readings=len(out['trace'])*2,correct=0,held=0,wrong=0,
                                      unknown=int(q is None),source_errors=int(out['source'] not in (None,source)),
                                      world_errors=int(out['world'] not in (None,world)))
                            for a,y in zip(out['answer'],values[12:],strict=True):
                                c['held' if a is None else 'correct' if a==(y^world) else 'wrong']+=1
                            if mode=='invariant':
                                require(c['wrong']==c['source_errors']==c['world_errors']==0,'invariant failure')
                            totals[mode][method].update(c)
                            logs.append([rec['scope'],f,j,start,source,world,mode,method,q,out])
    return dict(results=totals,traces=logs)


if __name__=='__main__':
    rev='--reverse' in sys.argv[4:]
    with parents(sys.argv[2:4]) as paths:
        sys.path[:0]=[str(paths[k]) for k in ('zero','vincent')]
        data=[case(s,l) for s,l in (EXTRA[::-1] if rev else EXTRA)]
    if rev:data.reverse()
    result=study(data)
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical([data,result]),mtime=0))
    print(json.dumps(result['results'],indent=2,sort_keys=True))
