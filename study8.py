"""Exhaust both answers for each authorized query before scoring any world."""
import gzip,sys,json
from itertools import product
from pathlib import Path
from julius.core import require,canonical,fingerprint
from julius.memory import Memory
from julius.shared import Readers,start,schedule,ingest,combine
from julius.live import parents
from worlds7 import generate,LAYOUTS

JOBS=[(s,l) for s in range(81000,81012) for l in LAYOUTS]

def branches():
    for indices in [(0,),(1,),(0,1)]:
        for values in product((0,1),repeat=len(indices)):
            yield ''.join('ab'[i]+str(y) for i,y in zip(indices,values)),indices,values

def case(s,l,saved=None):
    d,prior,_=generate(s,l)
    context=(fingerprint([prior,d]),'v1','bits')
    base,roots=start(context,d)
    if saved is None:
        native=Readers(prior,base,roots)
        rec=native.vincent(base,roots,d['target'],d['pool'])['coverage_probe']
        first=tuple(rec['x']) if rec else d['pool'][0]
        tools=[native.parent,native.child]
    else:
        first=tuple(saved['plan'][0])
        tools=saved['tools']
    plan=schedule(d,first)
    records={}
    for name,indices,values in branches():
        mem=Memory.restore(base.dump(),context,base.head)
        ids=roots.copy()
        observations=[(plan[i],y) for i,y in zip(indices,values)]
        mem=ingest(mem,context,ids,observations,d['pool'])
        report=native.read(mem,ids,d['target']) if saved is None else saved['records'][name]['report']
        final,claims=combine(mem,ids,d['target'],report)
        head=mem.head
        mem=Memory.restore(mem.dump(),context,head)
        mem.withdraw(ids[44],'probe withdrawn')
        require(all(not mem.active(k) for k in claims) and all(mem.active(k) for k in ids if k!=ids[44]),'cascade')
        require(all(mem.recall(x,predictions=True) is None for x in d['target']),'leaked forecast')
        x,y=mem.observation(ids[0])
        other=mem.record('observation','second-source',x,1-y)
        require(not mem.active(other) and not mem.active(ids[0]) and mem.recall(x) is None,'conflict')
        replay=Memory.restore(mem.dump(),context,mem.head)
        require(replay.recall(x) is None and replay.active(ids[1]),'replay conflict')
        records[name]=dict(report=report,final=final,head=head,retired=mem.head,claims=len(claims),roots=len(ids))
    return dict(seed=s,layout=l,tools=tools,plan=plan,records=records)

if __name__=='__main__':
    with parents(sys.argv[2:4]) as paths:
        sys.path[:0]=[str(paths[k]) for k in ('zero','vincent')]
        reverse='--reverse' in sys.argv[4:]
        rows=[case(s,l) for s,l in (JOBS[::-1] if reverse else JOBS)]
        if reverse:rows.reverse()
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(rows),mtime=0))
