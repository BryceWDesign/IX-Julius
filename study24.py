from collections import defaultdict,Counter
from random import Random
import json,sys,gzip
from pathlib import Path
from julius.curiosity import DOMAIN,METHODS,select
from julius.core import require,canonical,fingerprint

SEEDS=range(241000,241032)
FAMILIES=('xor','majority','switch','table','four','hidden','noise')


def world(seed,family):
    r=Random(seed)
    points=r.sample(DOMAIN,64)
    i,j,k,l=r.sample(range(6),4)
    mask=r.randrange(256)
    targets=points[:16]
    def label(x):
        a,b,c=x[i],x[j],x[k]
        if family=='majority':return int(a+b+c>=2)
        if family=='switch':return b if a else c
        if family=='table':return (mask>>(4*a+2*b+c))&1
        if family=='four':return a^b^c^x[l]
        if family=='hidden':return a^b^c^int(x in targets)
        return a^b^c
    rows=[(x,label(x)^int(family=='noise' and n==0)) for n,x in enumerate(points[16:28])]
    return rows,targets,label


def run(seed,family,method,reverse):
    rows,targets,label=world(seed,family)
    if reverse:rows.reverse()
    rng=Random(seed+777)
    trace=[]
    for j in range(5):
        d=select(rows,targets,method=method if j<4 else 'none',rng=rng)
        if d['question'] is None:break
        x=d['question']
        require(x not in targets and x not in dict(rows),'illegal')
        y=label(x)
        trace.append([d,y])
        rows.append((x,y))
    truth=list(map(label,targets))
    held=d['answers'].count(None)
    wrong=sum(v is not None and v!=y for v,y in zip(d['answers'],truth,strict=True))
    q=len(trace)
    return dict(steps=trace,final=d,metrics=dict(correct=16-held-wrong,wrong=wrong,held=held,
                questions=q,loss4=24*wrong+4*held+q))


def study(reverse=False):
    records={}
    stats=defaultdict(Counter)
    by_seed=defaultdict(Counter)
    for s in (SEEDS[::-1] if reverse else SEEDS):
        for f in FAMILIES:
            for m in METHODS:
                item=run(s,f,m,reverse)
                records[f'{s}/{f}/{m}']=item
                stats[f+'/'+m].update(item['metrics'])
                if f in FAMILIES[:4]:
                    stats['supported/'+m].update(item['metrics'])
                    by_seed[s][m]+=item['metrics']['loss4']
    tests={}
    for m in METHODS[-2:]:
        margins={}
        for other in METHODS[1:4]:
            diff=[r[other]-r[m] for r in by_seed.values()]
            margins[other]=dict(total4=sum(diff),worst_drop4=sum(diff)-max(diff))
        passed=all(min(v.values())>0 for v in margins.values()) and all(
            stats[f+'/'+m]['wrong']<=stats[f+'/split']['wrong'] for f in FAMILIES[4:])
        tests[m]=dict(margins=margins,passed=passed)
    return dict(totals=stats,tests=tests,digest=fingerprint(records)),records


if __name__=='__main__':
    summary,records=study('--reverse' in sys.argv)
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(records),mtime=0))
    print(json.dumps(summary,sort_keys=True,indent=2))
