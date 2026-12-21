"""Live calibration and precommitted trees. No prospective labels."""
import sys,gzip
from pathlib import Path
from julius.core import canonical,fingerprint
from julius.live import parents
from julius.shared import Readers,start
from julius.inquiry import candidates,plan,POLICIES
from worlds7 import generate,LAYOUTS

JOBS=[(s,l) for s in range(101000,101012) for l in LAYOUTS]
FAMILIES=('threshold','radius','blind')


def case(s,l,saved=None):
    d,prior,_=generate(s,l)
    scope=fingerprint([prior,d])
    mem,ids=start((scope,'initial','bits'),d)
    if saved is None:
        engine=Readers(prior,mem,ids)
        report=engine.read(mem,ids,d['pool']+d['target'])
        tools=[engine.parent,engine.child]
    else:
        report,tools=saved['native'],saved['tools']
    base=[a if a==b else None for a,b in zip(report['zero'],report['vincent'],strict=True)]
    plans={}
    for family in FAMILIES:
        rows=candidates(d['pool'],d['target'],base,family)
        plans[family]={p:plan(rows,p) for p in POLICIES}
    return dict(seed=s,layout=l,scope=scope,native=report,tools=tools,base=base,
                plans=plans,seal=fingerprint([scope,report,plans]))

if __name__=='__main__':
    reverse='--reverse' in sys.argv[4:]
    with parents(sys.argv[2:4]) as paths:
        sys.path[:0]=[str(paths[k]) for k in ('zero','vincent')]
        cases=[case(s,l) for s,l in (JOBS[::-1] if reverse else JOBS)]
    with Path(sys.argv[1]).open('xb') as f:
        f.write(gzip.compress(canonical(cases[::-1] if reverse else cases),mtime=0))
