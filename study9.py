"""Precompute native reactions before simulating source errors or scoring."""
import sys,gzip
from pathlib import Path
from julius.core import canonical,fingerprint,require
from julius.live import parents
from julius.shared import start,Readers,combine
from julius.router import probe
from julius.memory import Memory
from worlds9 import generate,JOBS


def case(s,l,saved=None):
    d,prior,_=generate(s,l)
    scope=fingerprint([prior,d])
    x=probe('kernel',d,None)
    base,ids=start((scope,'calibration','bits'),d)
    # Separate calibration from provisional external testimony.
    reader=Readers(prior,base,ids) if saved is None else None
    branches={}
    for y in (None,0,1):
        name=str(y)
        m=Memory.restore(base.dump(),(scope,'calibration','bits'),base.head)
        keys=ids.copy()
        if y is not None:
            keys.append(m.record('observation','panel',x,y))
        native=reader.read(m,keys,d['target']) if reader else saved['branches'][name]['native']
        claims=[]
        output=[]
        for target,z,v in zip(d['target'],native['zero'],native['vincent'],strict=True):
            if z is None or z!=v:
                output.append(None)
                continue
            pair=[m.record('prediction',owner,target,z,keys) for owner in ('zero','vincent')]
            k=m.record('prediction','julius',target,z,pair)
            require(m.roots(k)==set(keys),'counting shared evidence twice')
            claims.extend(pair+[k])
            output.append(m.recall(target,predictions=True)['value'])
        head=m.head
        if y is not None:
            m.withdraw(keys[-1],'panel receipt withdrawn')
            require(all(not m.active(k) for k in claims) and all(m.active(k) for k in ids),'dependency')
        branches[name]=dict(native=native,output=output,head=head,after=m.head)
    return dict(seed=s,layout=l,x=x,scope=scope,branches=branches)


if __name__=='__main__':
    reverse='--reverse' in sys.argv[4:]
    with parents(sys.argv[2:4]) as paths:
        sys.path[:0]=[str(paths[k]) for k in ('zero','vincent')]
        rows=[case(s,l) for s,l in (JOBS[::-1] if reverse else JOBS)]
    with Path(sys.argv[1]).open('xb') as f:
        f.write(gzip.compress(canonical(rows[::-1] if reverse else rows),mtime=0))
