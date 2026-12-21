"""Run one labeled validation batch with no target labels in the request."""
import sys,json
from pathlib import Path
from julius.core import require,canonical,normalize
from julius.live import Batch,parents
from score20 import direct


def process(request,roots,reverse=False):
    require(set(request)=={'domain','train','audit','pool','targets'},'request fields')
    domain=request['domain']
    train,audit,pool,targets=[request[k] for k in ('train','audit','pool','targets')]
    require(all(isinstance(r,(tuple,list)) and len(r)==2 for r in train+audit+pool),'pairs')
    labeled=audit+pool
    inputs=[x for x,y in labeled]+targets
    indices=list(range(len(inputs)))
    ix=lambda j:len(inputs)-1-j if reverse else j
    ids=list(map(ix,indices))
    batch=Batch(context='study20',domain=domain,root='host',training=train,
                inputs=inputs[::-1] if reverse else inputs,audit=ids[:len(audit)],
                pool=ids[len(audit):len(labeled)],targets=ids[len(labeled):],methods=('projection',))
    # The third proposal must also be fixed before exposing any check labels.
    values=direct(domain,[normalize(domain,x) for x,y in train],
                  [normalize(domain,y,answer=True) for x,y in train],
                  [normalize(domain,x) for x in inputs])
    values=json.loads(canonical(values))
    def reveal(method,allowed):
        return {i:labeled[ix(i)][1] for i in allowed}
    row=batch.run(roots,reveal,reverse=reverse)
    view=row['views']['projection']
    probes=list(map(ix,row['choices']['projection']))
    checks=list(range(len(audit)))+probes
    passed=all(canonical(values[i])==canonical(labeled[i][1]) for i in checks)
    decisions=[]
    for j,d in enumerate(view['decisions'],len(labeled)):
        require(ix(d['index'])==j,'target order')
        a=d['value']
        b=values[j] if passed else None
        # A conflict between the two parents cannot be overridden.
        combined=None if d['status']=='conflict' else b if a is None else a if b is None or a==b else None
        decisions.append(dict(julius=a,direct=b,combined=combined,status=d['status'],parents=d['proposals']))
    return dict(decisions=decisions,probes=[i-len(audit) for i in probes],direct_pass=passed,
                engines=view['engines'],audit_pass={k:v['passed'] for k,v in view['audit'].items()},
                work=view['budget']['work'])


if __name__=='__main__':
    require(len(sys.argv)==4,'request and two pinned ZIPs required')
    with parents(sys.argv[2:]) as roots:
        print(json.dumps(process(json.loads(Path(sys.argv[1]).read_bytes()),roots),indent=2,sort_keys=True))
