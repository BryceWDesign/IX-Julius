import sys,json
from random import Random
from collections import Counter
from itertools import combinations
from worlds17 import DOMAIN
from julius.referee import arbitrate
from julius.core import require,canonical,fingerprint
from study17 import run
from julius.live import parents

SEEDS=range(172000,172032)


def make(seed):
    rng=Random(seed)
    a,b,c,d,e,f=rng.sample(range(6),6)
    hidden=[x for x in DOMAIN if x[c]==x[d] and x[e]==x[f]]
    seen=rng.sample([x for x in DOMAIN if x not in hidden],32)
    def base(x):return x[a]^x[b]
    examples=[(x,base(x)) for x in seen]
    task=dict(train=examples[:20],audit=examples[20:24],target=seen[24:]+hidden)
    return task,seen,[base(x) for x in seen[24:]],[base(x) for x in hidden]


def covered(x,seen,width):
    return all(any(all(z[i]==x[i] for i in cols) for z in seen)
               for cols in combinations(range(6),width))


def report(data):
    require(set(data)==set(map(str,SEEDS)),'seeds')
    c=Counter()
    for s in SEEDS:
        t,seen,p,y=make(s)
        r=data[str(s)]
        require(r['inputs']==fingerprint([None,[t]]) and len(r['rows'])==1,'identity')
        z,v=[r['rows'][0][k]['preds'] for k in ('z','v')]
        pred=arbitrate(z,v,p)
        for i,(x,truth) in enumerate(zip(t['target'][8:],y,strict=True)):
            c['targets']+=1
            a,b=pred['zero'][i],pred['vincent'][i]
            if a==b and a is not None:c['shared']+=1
            for key in ('combined','screened'):
                answer=pred[key][i]
                if answer is None:continue
                c[key+'_answers']+=1
                c[key+'_base_errors']+=int(answer!=truth)
                c[key+'_shift_errors']+=int(answer==truth)
                if key=='screened':
                    c['shared_screened']+=int(a==b)
                    for w in (2,3):
                        if covered(x,seen,w):
                            c[str(w)+'_answers']+=1
                            c[str(w)+'_shift_errors']+=int(answer==truth)
    return c


if __name__=='__main__':
    from pathlib import Path
    import gzip
    rev='--reverse' in sys.argv[4:]
    with parents(sys.argv[2:4]) as roots:
        sys.path[:0]=[str(roots[k]) for k in ('zero','vincent')]
        data={str(s):run(None,[make(s)[0]],rev) for s in (SEEDS[::-1] if rev else SEEDS)}
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(data),mtime=0))
    print(json.dumps(report(data),sort_keys=True,indent=2))
