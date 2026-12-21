from blind17 import make as sparse,DOMAIN,covered,SEEDS
from julius.referee import arbitrate
from julius.core import fingerprint,require,canonical
from study17 import run
from julius.live import parents
from collections import Counter
import sys,json,gzip
from pathlib import Path


def make(seed):
    t,seen,p,y=sparse(seed)
    from random import Random
    a,b,*_=Random(seed).sample(range(6),6)
    extra=[x for x in DOMAIN if x not in seen and x not in t['target']]
    require(len(extra)==16,'additional examples')
    t['train']+=[(x,x[a]^x[b]) for x in extra]
    return t,seen+extra,p,y


def report(data):
    require(set(data)==set(map(str,SEEDS)),'inventory')
    c=Counter()
    for s in SEEDS:
        t,seen,p,y=make(s)
        r=data[str(s)]
        require(r['inputs']==fingerprint([None,[t]]) and len(r['rows'])==1,'identity')
        z,v=[r['rows'][0][k]['preds'] for k in ('z','v')]
        pred=arbitrate(z,v,p)
        for i,(x,truth) in enumerate(zip(t['target'][8:],y,strict=True)):
            c['targets']+=1
            require(covered(x,seen,3),'triple')
            a,b=pred['zero'][i],pred['vincent'][i]
            c['shared']+=int(a==b and a is not None)
            answer=pred['screened'][i]
            if answer is not None:
                c['answers']+=1
                c['base_errors']+=int(answer!=truth)
                c['shift_errors']+=int(answer==truth)
                c['shared_shift_errors']+=int(a==b==truth)
    return c


if __name__=='__main__':
    rev='--reverse' in sys.argv[4:]
    with parents(sys.argv[2:4]) as roots:
        sys.path[:0]=[str(roots[k]) for k in ('zero','vincent')]
        data={str(s):run(None,[make(s)[0]],rev) for s in (SEEDS[::-1] if rev else SEEDS)}
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(data),mtime=0))
    print(json.dumps(report(data),sort_keys=True,indent=2))
