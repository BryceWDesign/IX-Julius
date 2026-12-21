"""Precompute exact native fits keyed by calibration content, before scoring."""
import sys,gzip
from pathlib import Path
from julius.core import require,canonical,fingerprint
from julius.shared import Readers,start
from julius.live import parents
from worlds7 import LAYOUTS,generate

JOBS=[(s,l) for s in range(121000,121012) for l in LAYOUTS]


def setup(s,l):
    d,prior,truth=generate(s,l)
    scope=fingerprint([d,prior])
    origin=(0,)*6
    j=next(i for i in range(3,6) if truth(tuple(int(k==i) for k in range(6)),'stable')!=truth(origin,'stable'))
    other=3+(j-2)%3
    def law(x,code):
        return truth(x,'stable')^(x[j]^x[other] if code>=2 else 0)^(code%2)
    return d,prior,scope,law


def case(s,l,saved=None):
    d,prior,scope,law=setup(s,l)
    fits={}
    for code in range(4):
        rows=[[x,law(x,code)] for x,y in d['train']+d['audit']]
        key=fingerprint(rows)
        if saved is None:
            mem,ids=start((scope,'fit','bits'),dict(train=rows[:40],audit=rows[40:]))
            engine=Readers(prior,mem,ids)
            native=engine.read(mem,ids,d['pool']+d['target'])
            tools=[engine.parent,engine.child]
        else:
            native=saved['fits'][key]['native']
            tools=saved['fits'][key]['tools']
        require(native['zero']==[law(x,code) for x in d['pool']+d['target']],'native fit')
        require(native['audit'] or native['vincent']==[None]*20,'audit leak')
        fits[key]=dict(scope=scope,data=rows,native=native,tools=tools)
    require(len(fits)==4,'bank')
    return dict(seed=s,layout=l,scope=scope,fits=fits)


if __name__=='__main__':
    reverse='--reverse' in sys.argv[4:]
    with parents(sys.argv[2:4]) as paths:
        sys.path[:0]=[str(paths[k]) for k in ('zero','vincent')]
        cases=[case(s,l) for s,l in (JOBS[::-1] if reverse else JOBS)]
    with Path(sys.argv[1]).open('xb') as f:
        f.write(gzip.compress(canonical(cases[::-1] if reverse else cases),mtime=0))
