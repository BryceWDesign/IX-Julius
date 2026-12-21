"""Native Zero worker. A detached monitoring state per unique observation."""
import sys,json,time
from copy import deepcopy

def grant(tag,x,y=None):
    return Grant(tag,len(x)//3,lambda i,j:x[3*i+j],None if y is None else lambda:y)

def fit(model,name,tr,au):
    def data(prefix,rows):
        return [grant(name+prefix+str(i),x,y) for i,(x,y) in enumerate(rows)]
    return model.acquire_round({name:(len(tr[0][0])//3,data('tr',tr),data('au',au))})[name]

def predict(model,xs,prefix):
    records=[model.predict('B',grant(prefix+str(i),x)) for i,x in enumerate(xs)]
    return dict(values=[r['value'] for r in records],
                calls=sum(len(r['trace']['calls']) for r in records),
                reads=sum(len(r['trace']['receipts']) for r in records))

if __name__=='__main__':
    sys.path.insert(0,sys.argv[1])
    from ix_zero.lifecycle_v10 import Grant,Lifecycle
    r=json.loads(input())
    life=Lifecycle()
    a=fit(life,'A',r['source'],r['validation'])
    b=fit(life,'B',r['train'],r['audit'])
    if not a['tool'] or not b['tool'] or not any(f[0]=='call' and f[1]==a['tool']['identity']
        for f in b['program']['features']):raise ValueError('nested capability missing')
    pre=predict(life,[x for x,_ in r['train']+r['audit']]+r['pool']+r['target'],'pre')
    print(json.dumps(dict(pre=pre,parent=a['tool']['identity'],child=b['tool']['identity'],
                          program=b['program'])),flush=True)
    for line in sys.stdin:
        x,y=json.loads(line)
        if x not in r['pool'] or type(y) is not int or y not in (0,1):raise ValueError('grant')
        model=deepcopy(life)
        start=time.process_time_ns()
        rec=model.monitor('B',grant('check',x,y))
        elapsed=time.process_time_ns()-start
        print(json.dumps(dict(monitor_ns=elapsed,post=predict(model,r['target'],'after'),
                              blocked=b['tool']['identity'] in rec['blocked'],
                              expected=rec['value'])),flush=True)
