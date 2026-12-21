"""Independently reissue unchanged calibration under v2. Reject old graph and keys."""
import sys,json,gzip
from pathlib import Path
from julius.core import ContractError,canonical,fingerprint,require
from julius.live import parents
from julius.memory import Memory
from julius.shared import Readers,start,ingest,combine
from worlds7 import generate
from score8 import load

def reset(row,native=True,saved=None):
    d,prior,truth=generate(row['seed'],row['layout'])
    name=fingerprint([prior,d])
    old=(name,'v1','bits')
    new=(name,'v2','bits')
    a,b=map(tuple,row['plan'])
    results={}
    for w in ['recovery','reversal']:
        first=truth(a,'stable')^int(w=='recovery')
        second=truth(b,'stable')^int(w=='reversal')
        m,ids=start(old,d)
        m=ingest(m,old,ids,[(a,first)],d['pool'])
        try:Memory.restore(m.dump(),new,m.head)
        except ContractError:pass
        else:raise AssertionError('old version accepted')
        fresh,keys=start(new,d)
        require(not any(fresh.active(k) for k in ids),'cross-version key')
        if native:engine=Readers(prior,fresh,keys)
        fresh=ingest(fresh,new,keys,[(b,second)],d['pool'])
        require(fresh.recall(a) is None,'stale fact')
        t=engine.read(fresh,keys,d['target']) if native else saved[w]['report']
        out,_=combine(fresh,keys,d['target'],t)
        baseline=row['records']['b'+str(second)]
        require(out==baseline['final'] and t==baseline['report'],'reset drift')
        results[w]=dict(report=t,head=fresh.head)
    return results

if __name__=='__main__':
    with parents(sys.argv[2:4]) as paths:
        sys.path[:0]=[str(paths[k]) for k in ('zero','vincent')]
        rows=load('live8.gz')
        rev='--reverse' in sys.argv[4:]
        result=[reset(r) for r in (rows[::-1] if rev else rows)]
        if rev:result.reverse()
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(result),mtime=0))
