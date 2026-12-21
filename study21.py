"""Generate portable closed-batch snapshots or replay them in another process."""
from collections import Counter,defaultdict
from pathlib import Path
from copy import deepcopy
import json,gzip,sys
from compare import read
from fresh20 import batch
from julius.compat import build,receipt,resume,layout,MODES
from julius.core import require,canonical,fingerprint,ContractError

ROOT=Path(__file__).resolve().parent
CTX=('compatibility','v1','fixture-host')


def generate(results):
    packets={}
    anchors={}
    for name,r,_ in batch():
        p=build(r,results[name],*CTX,1)
        packets[name]=json.loads(p)
        anchors[name]=receipt(p)
    return packets,anchors


def study(packets,anchors,results,reverse=False):
    groups=defaultdict(list)
    jobs=list(batch())
    require(set(packets)==set(anchors)==set(results)=={n for n,r,y in jobs},'inventory')
    totals=defaultdict(Counter)
    def reject(key,*args):
        try:resume(*args)
        except ContractError:totals['rejected'][key]+=1
        else:raise AssertionError(key)
    for name,r,y in (jobs[::-1] if reverse else jobs):
        groups[fingerprint(layout(r))].append((name,r,y))
        p=canonical(packets[name])
        a=anchors[name]
        d=results[name]
        current,g=resume(p,a,r,*CTX,1)
        require(p==build(r,d,*CTX,1),'input correspondence')
        c=totals[r['domain']]
        c['cases']+=1
        c['bytes']+=len(p)
        require(all(g.recall(x) is None for x in r['targets']),'forecast leaked')
        for i,(x,v) in enumerate(r['pool']):
            require((g.recall(x) is not None)==(i in d['probes']),'unused label')
        for mode in MODES:
            require(canonical(current[mode])==canonical([z[mode] for z in d['decisions']]),'prediction drift')
            c[mode]+=sum(v is not None for v in current[mode])
        c['positions']+=len(y)
        changed=deepcopy(r)
        for i,pair in enumerate(changed['pool']):
            if i not in d['probes']:pair[1]=None
        require(build(changed,d,*CTX,1)==p,'unused answer affected checkpoint')
        withdrawn=build(r,d,*CTX,2,[0])
        blocked,_=resume(withdrawn,receipt(withdrawn),r,*CTX,2)
        require(all(v is None for values in blocked.values() for v in values),'stale dependent')
        reject('previous_receipt',p,receipt(withdrawn),r,*CTX,2)
        reject('generation',p,a,r,*CTX,2)
        reject('source',p,a,r,CTX[0],CTX[1],'different',1)
        reject('revision',p,a,r,CTX[0],'v2',CTX[2],1)
        reject('scope',p,a,r,'other',CTX[1],CTX[2],1)
        altered=deepcopy(r)
        altered['targets'].reverse()
        reject('target_order',p,a,altered,*CTX,1)
        for field,i in [('audit',0),('train',0),('pool',d['probes'][0])]:
            altered=deepcopy(r)
            v=altered[field][i][1]
            if isinstance(v,list):v[0][0]=(v[0][0]+1)%4
            else:altered[field][i][1]=1-v
            reject(field,p,a,altered,*CTX,1)
    for items in groups.values():
        items.sort(key=lambda row:row[0])
        for (src,_,_),(dst,r,y) in zip(items,items[1:]+items[:1]):
            require(src!=dst,'layout control')
            reject('different_task',canonical(packets[src]),anchors[src],r,*CTX,1)
            for arm,n in [('layout_only',src),('correct_task',dst)]:
                for d,b in zip(results[n]['decisions'],y,strict=True):
                    v=d['julius']
                    totals[arm]['held' if v is None else 'correct' if v==b else 'wrong']+=1
    return dict(stats=totals,layouts=len(groups),packet_digest=fingerprint(packets))


if __name__=='__main__':
    results=read(ROOT/'fresh20.gz')
    if sys.argv[1]=='write':
        data,anchors=generate(results)
        with open(sys.argv[2],'xb') as f:f.write(gzip.compress(canonical(data),mtime=0))
        with open(sys.argv[3],'xb') as f:f.write(canonical(anchors))
    else:
        data=read(sys.argv[2])
        anchors=json.loads(Path(sys.argv[3]).read_bytes())
        print(json.dumps(study(data,anchors,results,'--reverse' in sys.argv),sort_keys=True,indent=2))
