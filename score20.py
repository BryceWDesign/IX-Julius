"""Independent scoring of audited parent proposals and direct controls."""
from itertools import combinations
from collections import defaultdict,Counter
from julius.core import canonical,require
from julius.live import METHODS
from study20 import cases,EXTRA
from compare import read
import json,sys


def direct(domain,train,values,inputs):
    if domain=='bits':
        for size in range(1,7):
            for cols in combinations(range(6),size):
                def key(x):return tuple(x[i] for i in cols)
                table={}
                for x,y in zip(train,values,strict=True):
                    if table.setdefault(key(x),y)!=y:break
                else:return [table.get(key(x)) for x in inputs]
    if domain=='numbers':
        rules=[sum,len,min,max,lambda x:x[0],lambda x:x[-1],lambda x:len(set(x)),
               lambda x:x[0]*x[-1],lambda x:sum(a<b for a,b in zip(x,x[1:])),
               lambda x:sum(v<0 for v in x),lambda x:sum(v>0 for v in x)]
        rules.extend(lambda x,d=d:max(x)-min(x)+d for d in (0,1,-1,2,-2))
    else:
        rules=[lambda x:x,lambda x:x[::-1],lambda x:tuple(zip(*x)),
               lambda x:tuple(zip(*x[::-1])),lambda x:tuple(zip(*x))[::-1],
               lambda x:tuple(x[0] for _ in x),lambda x:tuple(x[-1] for _ in x)]
        for k in (-1,1):
            rules.append(lambda x,k=k:tuple(r[k:]+r[:k] for r in x))
        for a,b in combinations(range(4),2):
            rules.append(lambda x,a=a,b=b:tuple(tuple({a:b,b:a}.get(v,v) for v in r) for r in x))
    for rule in rules:
        if all(rule(x)==y for x,y in zip(train,values,strict=True)):
            return [rule(x) for x in inputs]
    return [None]*len(inputs)


def score(rows):
    jobs=list(cases())
    require(len(rows)==len(jobs)==138,'case count')
    rev=rows[0]['reverse']
    require([r['case'] for r in rows]==list(range(len(rows)))[::-1 if rev else 1],'order')
    totals=defaultdict(lambda:defaultdict(Counter))
    statuses=defaultdict(Counter)
    for c,r in zip(jobs,rows[::-1] if rev else rows,strict=True):
        require(r['reverse']==rev,'reverse')
        domain=c['domain']
        n=len(c['inputs'])
        def index(i):return n-1-i if rev else i
        offers={k:v[::-1] if rev else v for k,v in r['offers'].items()}
        offers['direct']=json.loads(canonical(direct(domain,c['train'],c['training'],c['inputs'])))
        labels=json.loads(canonical(c['labels']))
        for method in METHODS:
            view=r['views'][method]
            probes=list(map(index,r['choices'][method]))
            require(len(set(probes))==2 and set(probes)<=set(c['pool']),'probe roles')
            checks=c['audit']+probes
            passes={k:all(v[i]==labels[i] for i in checks) for k,v in offers.items()}
            require(all(passes[k]==v['passed'] for k,v in view['audit'].items()),'audits')
            for i,d in zip(c['target'],view['decisions'],strict=True):
                pred={k:v[i] if passes[k] else None for k,v in offers.items()}
                a,b=pred['zero'],pred['vincent']
                expected=b if a is None else a if b is None or a==b else None
                require(index(d['index'])==i and d['value']==expected,'vote')
                pred.update(julius=expected,agreement=a if a==b else None,abstain=None,
                            zero_first=b if a is None else a,vincent_first=a if b is None else b)
                for group in ('all',domain,domain+'/'+c['family'],
                              'added' if c['family'] in EXTRA[domain] else 'original'):
                    key=method+'/'+group
                    statuses[key][d['status']]+=1
                    for k,v in pred.items():
                        h=int(v is None)
                        w=int(not h and v!=labels[i])
                        totals[key][k].update(correct=1-h-w,wrong=w,held=h,loss=6*w+h)
    for key,arms in totals.items():
        if not key.endswith('/bits') and '/bits/' not in key:arms.pop('tree',None)
    passed=all(arms['julius']['loss']<arms[k]['loss'] for g in ('all','bits','numbers','grids')
               for arms in [totals['projection/'+g]] for k in ('zero','vincent','direct','tree') if k in arms)
    return dict(counts=totals,status=statuses,superiority=passed)


if __name__=='__main__':print(json.dumps(score(read(sys.argv[1])),sort_keys=True,indent=2))
