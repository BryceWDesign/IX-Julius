"""Native Zero gets one optional derived port. Vincent reads untouched six-bit inputs."""
import sys,gzip
from pathlib import Path
from julius.live import parents
from julius.core import canonical,require,fingerprint,ContractError
from julius.operation import decide,Operation
from julius.reconstruct import INDEX
from julius.adapt import encode
from worlds16 import SEEDS,KINDS,suite

ARMS=('raw','tree','legacy','extended','removed','restored','compiled','sham')


def zero(task,path,feature=None,tree=False):
    from ix_zero.lifecycle_v10 import Grant,Lifecycle
    model=Lifecycle(raw_only=tree)
    def grant(name,x,y=None):
        points=encode(x,path)
        if feature is not None:points=points+(feature(x),0,0)
        return Grant(name,len(points)//3,lambda i,j:points[3*i+j],None if y is None else lambda:y)
    def batch(k):return [grant(k+str(i),x,y) for i,(x,y) in enumerate(task[k])]
    t=model.acquire_round({'z':(3 if feature is not None else 2,batch('train'),batch('audit'))})['z']
    preds=[model.predict('z',grant('query'+str(i),x))['value'] for i,x in enumerate(task['target'])]
    return dict(preds=preds,admitted=t['tool'] is not None,program=t['program'],work=t['work'])


def vincent(task):
    from vincent.factorization import investigate_factorization
    def pairs(k):return [dict(x=x,y=y) for x,y in task[k]]
    v=investigate_factorization(dict(factorization=dict(channels=6,observations=pairs('train'),
            audit=pairs('audit'),queries=task['target'],eligible=[])))
    return dict(preds=[r['audited'] for r in v['predictions']],audit=v['audit_pass'],
                fits=v['fit_count'],work=v['work'])


def trial(seed,kind,other,reverse):
    source,offers,_=suite(seed,kind)
    decision=decide(source[::-1] if reverse else source)
    if reverse:
        # Compare the source-order invariant decisions. Keep a canonical input receipt.
        forward=decide(source)
        require(decision['op']==forward['op'] and decision['base']['selected']==forward['base']['selected']
                and decision['search']==forward['search'],'source order')
        decision=forward
    path=decision['base']['selected']
    op=decision['op']
    fun=Operation(op) if op else None
    sham=Operation(other) if other else None
    table=fun.compile() if fun else None
    out=[]
    for t in (offers[::-1] if reverse else offers):
        v=vincent(t)
        results={}
        for k in (ARMS[::-1] if reverse else ARMS):
            used=None
            if k=='extended':used=fun
            if k=='compiled' and fun:used=lambda x:table[INDEX[x]]
            if k=='sham' and fun:used=sham
            if k=='restored' and fun:
                fun.remove()
                try:fun(t['target'][0])
                except ContractError:pass
                else:raise AssertionError('withdrawal')
                fun.restore(op)
                used=fun
            results[k]=zero(t,() if k in ('raw','tree') else path,used,k=='tree')
        require(results['legacy']==results['removed'] and
                results['extended']==results['restored']==results['compiled'],'ablation')
        out.append(dict(vincent=v,zero=results))
    return dict(seed=seed,kind=kind,decision=decision,sham=other,
                seal=fingerprint([source,decision,other]),tasks=out[::-1] if reverse else out)


if __name__=='__main__':
    rev='--reverse' in sys.argv[4:]
    jobs=[(s,k) for s in SEEDS for k in KINDS]
    with parents(sys.argv[2:4]) as paths:
        sys.path[:0]=[str(paths[k]) for k in ('zero','vincent')]
        bank=[decide(suite(s,'novel')[0])['op'] for s in SEEDS]
        rows=[trial(s,k,bank[(SEEDS.index(s)+1)%len(SEEDS)],rev) for s,k in (jobs[::-1] if rev else jobs)]
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(rows),mtime=0))
