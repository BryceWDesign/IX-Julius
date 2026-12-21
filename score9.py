"""Reconstruct panel receipts and score only after the policy has committed."""
import gzip,json,sys
from collections import Counter,defaultdict
from pathlib import Path
from julius.core import canonical,fingerprint,require
from julius.evidence import Review,resolve,METHODS
from worlds9 import JOBS,WORLDS,PROFILES,generate,answer,panel

ROOT=Path(__file__).resolve().parent
ALL=METHODS+('unmonitored',)


def load(path):
    return json.loads(gzip.decompress((ROOT/path).read_bytes()))


def twins(row,truth):
    s,l,x=row['seed'],row['layout'],row['x']
    receipts=[]
    for w,other in [('stable','reversed'),('reversed','stable')]:
        y=answer(truth,x,w)
        misleading=panel(s,l,'common_inversion',y)
        honest=panel(s,l,'noise',answer(truth,x,other))
        for r in honest:r['value']=answer(truth,x,other)
        require(y!=answer(truth,x,other) and honest==misleading,'observable mismatch')
        a=Review(row['scope'],x,honest,'history')
        b=Review(row['scope'],x,misleading,'history')
        require(a.key==b.key and a.release(row['scope'],x,a.key)==b.release(row['scope'],x,b.key),'oracle leak')
        receipts.append(a.key)
    return receipts


def committed(row,reports,reverse):
    x,scope=row['x'],row['scope']
    if reverse:reports=reports[::-1]
    out={}
    for method in (METHODS[::-1] if reverse else METHODS):
        verdict=Review(scope,x,reports,method)
        prediction=verdict.release(scope,x,verdict.key)
        out[method]=[prediction,verdict.key]
        if method=='history':
            retry=Review(scope,x,reports[::-1]+[reports[0]],method)
            require(retry.key==verdict.key,'order or duplicate drift')
            verdict.withdraw(reports[0]['id'])
            require(verdict.release(scope,x,verdict.key) is None,'stale verdict')
    return out


def score(rows,reverse=False):
    require([(r['seed'],r['layout']) for r in rows]==JOBS,'inventory')
    groups=defaultdict(lambda:defaultdict(Counter))
    records=[]
    for row in (rows[::-1] if reverse else rows):
        s,l,x=row['seed'],row['layout'],row['x']
        d,_,truth=generate(s,l)
        branches=row['branches']
        require(tuple(x) in d['pool'],'ineligible')
        base=truth(tuple(x),'stable')
        for k,v in branches.items():
            t=v['native']
            require(t['checks']==([] if k=='None' else [[base,int(k)!=base]]),'monitor')
            if k!='None' and int(k)!=base:require(v['output']==[None]*8,'failed block')
            require(t['audit'] or t['vincent']==[None]*8,'unaudited')
        record=dict(scope=row['scope'],twins=twins(dict(row,x=tuple(x)),truth),panels={})
        # Repeated visible panels need only one computation per case.
        cache={}
        for profile in PROFILES:
            for w in WORLDS:
                y=answer(truth,tuple(x),w)
                reports=panel(s,l,profile,y)
                digest=fingerprint(reports)
                if digest not in cache:cache[digest]=committed(row,reports,reverse)
                verdicts=cache[digest]
                record['panels'][profile+'/'+w]=dict(panel=digest,receipts=verdicts)
                labels=[answer(truth,t,w) for t in d['target']]
                for method in ALL:
                    c=Counter(correct=0,wrong=0,held=0,accepted_true=0,accepted_false=0,declined=0)
                    if method=='unmonitored':
                        batch=branches['None']['output']
                    else:
                        bit=verdicts[method][0]
                        c['declined' if bit is None else 'accepted_true' if bit==y else 'accepted_false']+=1
                        batch=[None]*8 if bit is None else branches[str(bit)]['output']
                    for p,target in zip(batch,labels,strict=True):
                        c['held' if p is None else 'correct' if p==target else 'wrong']+=1
                    c['loss']=6*c['wrong']+c['held']
                    for g in ('total',s,profile,w):groups[g][method].update(c)
        records.append(record)
    if reverse:records.reverse()
    def check(drop=None):
        def metric(m,k):return groups['total'][m][k]-(groups[drop][m][k] if drop is not None else 0)
        margin=min(metric(m,'loss') for m in ALL if m!='history')-metric('history','loss')
        errors=metric('history','wrong')-min(metric(m,'wrong') for m in ALL if m not in ('history','withhold'))
        return dict(margin=margin,excess_errors=errors,passed=margin>0 and errors<=0)
    checks={str(i):check(i) for i in sorted(set(s for s,l in JOBS))}
    checks['all']=check()
    return dict(results={k:v for k,v in groups.items() if isinstance(k,str)},checks=checks,
                passed=all(c['passed'] for c in checks.values()),twins=2*len(records),
                receipts=fingerprint(records)),records


if __name__=='__main__':
    reverse='--reverse' in sys.argv
    result,receipts=score(load('reverse9.gz' if reverse else 'live9.gz'),reverse)
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(receipts),mtime=0))
    print(json.dumps(result,indent=2,sort_keys=True))
