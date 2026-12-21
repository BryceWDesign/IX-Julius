"""Interactive single-case endpoint. Zero receives no monitoring labels until prediction."""
import sys,json
from copy import deepcopy

def receive():
    return json.loads(input())

def send(x):
    print(json.dumps(x),flush=True)

def vincent(r):
    from vincent.factorization import investigate_factorization
    def pairs(data):return [dict(x=x,y=y) for x,y in data]
    report=investigate_factorization({'factorization':dict(channels=6,observations=pairs(r['train']),
        audit=pairs(r['audit']),queries=r['target'],eligible=r['pool'],coverage_order=3)})
    return {k:report[k] for k in ['coverage_probe','next_inquiry','fit_count','search_truncated','work']}

def zero(r):
    from ix_zero.lifecycle_v10 import Lifecycle,Grant
    def grant(tag,x,y=None):
        return Grant(tag,len(x)//3,lambda i,j:x[3*i+j],None if y is None else lambda:y)
    def fit(model,name,tr,au):
        def data(prefix,rows):
            return [grant(name+prefix+str(i),x,y) for i,(x,y) in enumerate(rows)]
        return model.acquire_round({name:(len(tr[0][0])//3,data('tr',tr),data('au',au))})[name]
    life=Lifecycle()
    a=fit(life,'A',r['source'],r['validation'])
    b=fit(life,'B',r['train'],r['audit'])
    cold=fit(Lifecycle(),'B',r['train'],r['audit'])
    def predict(model,tag):
        rows=[model.predict('B',grant(tag+str(i),x)) for i,x in enumerate(r['target'])]
        return [p['value'] for p in rows],sum(len(p['trace']['calls']) for p in rows)
    pre,calls=predict(life,'forecast')
    if not a['tool'] or not b['tool'] or not any(f[0]=='call' and f[1]==a['tool']['identity']
        for f in b['program']['features']) or calls<2*len(pre):raise ValueError('missing reuse')
    send(dict(pre=pre,calls=calls,cold_admitted=cold['tool'] is not None,program=b['program'],
              parent=a['tool']['identity'],child=b['tool']['identity']))
    for i in range(6):
        x,y=receive()
        if x not in r['pool']:raise ValueError('ineligible')
        model=deepcopy(life)
        m=model.monitor('B',grant('probe',x,y))
        post,n=predict(model,'post')
        send(dict(post=post,blocked=b['tool']['identity'] in m['blocked'],
                  probe_prediction=m['value'],calls=n))

if __name__=='__main__':
    sys.path.insert(0,sys.argv[2])
    if sys.argv[1]=='zero':zero(receive())
    else:send(vincent(receive()))
