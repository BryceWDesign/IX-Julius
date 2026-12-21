"""Additional live negative controls. These are not part of the 218 comparison cases."""
from pathlib import Path
from copy import deepcopy
import json,sys
from julius.live import parents
from campaign import evaluate
from tasks import tasks
from julius.core import require,canonical
from diagnostic import generate
from julius.policy import gaps

def projection(rows):
    results=[]
    for r in rows:
        c,_,fn=generate(r['seed'])
        known=[x for x,_ in c['train']+c['audit']]
        pick=max(c['pool'],key=lambda x:gaps('bits',x,known))
        results.append(dict(seed=r['seed'],pick=list(pick),detects=fn(pick,'region')!=fn(pick,'stable'),
                            same=list(pick)==r['vincent']['coverage_probe']['x']))
    return results

def signature(r):
    return dict(packet=[a['binding'] for a in r['attempts']],offers=r['offers'],choices=r['choices'],
                decisions={k:[v['audit'],v['decisions']] for k,v in r['views'].items()})

def run(paths):
    out={}
    for i,c in enumerate(tasks()):
        d=c['domain']
        if d in out:continue
        pre=signature(evaluate(i,c,paths))
        def change(indices):
            other=deepcopy(c)
            for j in indices:
                v=other['labels'][j]
                if d=='grids':
                    g=[list(row) for row in v]
                    g[0][0]=(g[0][0]+1)%4
                    other['labels'][j]=g
                else:other['labels'][j]=1-v
            return signature(evaluate(i,other,paths))
        post=change(c['target'])
        require(canonical(pre)==canonical(post),'target label leakage')
        audit=change(c['audit'])
        for k in ['packet','offers','choices']:
            require(canonical(pre[k])==canonical(audit[k]),'early audit leakage')
        require(pre['decisions']!=audit['decisions'],'insensitive control')
        out[d]=dict(case=i,targets_invariant=True,audit_before_freeze_invariant=True,
                    audit_after_freeze_changed=True,requests=pre['packet'])
    return out

if __name__=='__main__':
    with parents(sys.argv[1:]) as paths:result=run(paths)
    rows=json.loads(Path(__file__).with_name('diagnostic.json').read_bytes())['rows']
    print(json.dumps(dict(negative_controls=result,post_hoc_projection=projection(rows)),indent=2))
