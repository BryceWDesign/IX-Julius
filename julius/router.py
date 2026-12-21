"""Select at most one probe method using only prior evidence and unlabeled geometry."""
from .core import require
from .challenge import distance,challenge,DOMAIN
from .interaction import vincent

ARMS=('skip','neighbors','kernel','julius','vincent')
PRICES={'low':1,'primary':6,'high':20}
LABEL=0.25
CPU_MS=0.02

def geometry(pool,target):
    require(len(pool)==12 and len(target)==8 and len(set(pool+target))==20 and
            set(pool+target)<=set(DOMAIN),'invalid geometry')
    matrix=[[distance(x,y) for y in target] for x in pool]
    near=[r.count(1) for r in matrix]
    pairs=[distance(x,y) for i,x in enumerate(target) for y in target[:i]]
    return (max(near),sum(near),near.count(0),sum(r.count(2) for r in matrix),
            sum(1 for r in matrix if r.count(1)>=2),pairs.count(1),pairs.count(2))

def select(model,pool,target,price,*,grant=1,allowed=ARMS):
    require(type(grant) is int and grant in (0,1),'label grant')
    require('skip' in allowed and set(allowed)<=set(ARMS),'method grant')
    require(price in PRICES,'price')
    if not grant or set(allowed)=={'skip'}:
        return dict(arm='skip',neighbors=[],estimates={})
    vector=geometry(pool,target)
    def dist(i):
        return sum(abs(a-b)/span for a,b,span in zip(vector,model['features'][i],model['ranges'],strict=True))
    # Include all neighbors tied for 16th. An arbitrary row order must not decide eligibility.
    distances=list(map(dist,range(len(model['features']))))
    cutoff=sorted(distances)[15]
    chosen=[i for i,v in enumerate(distances) if v<=cutoff]
    estimates={k:sum(model['loss'][price][k][i] for i in chosen)/len(chosen)
               for k in ARMS if k in allowed}
    return dict(arm=min(estimates,key=estimates.get),neighbors=chosen,estimates=estimates)

def probe(arm,d,values):
    require(arm in ARMS,'unknown method')
    if arm=='skip':return None
    pool=d['pool']
    if arm=='vincent':
        recommendation=vincent(d)['coverage_probe']
        return tuple(recommendation['x']) if recommendation else pool[0]
    if arm=='julius':
        seen=d['train']+d['audit']
        all_x=[x for x,y in seen]+pool+d['target']
        return challenge(seen,pool,d['target'],dict(zip(all_x,values,strict=True)))['choice'] or pool[0]
    def rank(x):
        ds=[distance(x,y) for y in d['target']]
        return ds.count(1) if arm=='neighbors' else sum(1<<(6-n) for n in ds)
    return max(pool,key=rank)

def dispatch(model,d,values,price,*,grant=1,allowed=ARMS):
    require(set(d)=={'train','audit','pool','target'},'unexpected metadata')
    decision=select(model,d['pool'],d['target'],price,grant=grant,allowed=allowed)
    x=probe(decision['arm'],d,values)
    require((x is None and decision['arm']=='skip') or (grant==1 and x in d['pool']),'probe scope')
    return dict(decision,x=x)
