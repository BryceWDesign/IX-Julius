"""Only send observations and query inputs to native inference."""
import sys,gzip
from pathlib import Path
from julius.core import canonical,fingerprint
from julius.live import parents
from julius.operation import decide,Operation
from study16 import zero,vincent
from worlds17 import synthetic,arc,SEEDS,FAMILIES


def jobs():
    for seed in SEEDS:
        for family in FAMILIES:
            src,cases,feature=synthetic(seed,family)
            yield str(seed)+'-'+family,src,cases,feature
    for name,t,p,y,_ in arc():yield 'arc-'+name,None,[(t,p,y)],None


def run(src,tasks,reverse):
    d=decide(src) if src else None
    op=Operation(d['op']) if d and d['op'] else None
    path=d['base']['selected'] if d else ()
    rows=[]
    for t in (tasks[::-1] if reverse else tasks):
        z=lambda:zero(t,path,op)
        v=lambda:vincent(t)
        if reverse:b,a=v(),z()
        else:a,b=z(),v()
        rows.append(dict(z=a,v=b))
    return dict(decision=d,inputs=fingerprint([src,tasks]),rows=rows[::-1] if reverse else rows)


if __name__=='__main__':
    rev='--reverse' in sys.argv[4:]
    batch=[(name,src,[t for t,p,y in cases]) for name,src,cases,_ in jobs()]
    with parents(sys.argv[2:4]) as roots:
        sys.path[:0]=[str(roots[k]) for k in ('zero','vincent')]
        records={n:run(src,ts,rev) for n,src,ts in (batch[::-1] if rev else batch)}
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(records),mtime=0))
