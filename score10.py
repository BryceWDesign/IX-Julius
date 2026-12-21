"""External evaluator and independent exhaustive decision-tree check."""
import gzip,json,sys
from collections import Counter,defaultdict
from pathlib import Path
from julius.core import require,fingerprint,canonical
from julius.inquiry import candidates,execute,POLICIES
from study10 import FAMILIES,JOBS
from worlds7 import generate

ROOT=Path(__file__).resolve().parent


def load(name):
    return json.loads(gzip.decompress((ROOT/name).read_bytes()))


def optima(rows):
    # Enumerate all root and branch choices, scoring the resulting partitions.
    available=[i for i in range(12) if all(r[i]!=None for r in rows)]
    def terminal(indices):
        uncertain=sum(len({rows[i][j] for i in indices})>1 or rows[indices[0]][j] is None
                      for j in range(12,20)) if indices else 0
        return 4*len(indices)*uncertain
    def groups(indices,q):
        return [[i for i in indices if rows[i][q]==b] for b in [0,1]]
    def options(indices,first):
        costs={None:(terminal(indices),0)}
        for second in available:
            if second!=first:
                costs[second]=(len(indices)+sum(terminal(part) for part in groups(indices,second)),len(indices))
        return costs
    all_ids=list(range(len(rows)))
    active=fixed=(terminal(all_ids),0)
    for first in available:
        a,b=[options(part,first) for part in groups(all_ids,first)]
        for i,(u,v) in a.items():
            for j,(w,z) in b.items():
                cost=(len(rows)+u+w,len(rows)+v+z)
                active=min(active,cost)
                if i==j:fixed=min(fixed,cost)
    return active,fixed


def worlds(d,truth,family):
    xs=d['pool']+d['target']
    for cutoff in range(8 if family=='radius' else 9):
        for flip in ([0,1] if family=='blind' else [0]):
            values=[]
            for j,x in enumerate(xs):
                rank=(sum(a!=b for a,b in zip(x,d['pool'][0])) if family=='radius'
                      else int(''.join(map(str,x[:3])),2))
                v=truth(x,'stable')
                if rank>=cutoff:v=1-v
                if flip and j==12:v=1-v
                values.append(v)
            yield values


def score(records,reverse=False):
    require([(r['seed'],r['layout']) for r in records]==JOBS,'inventory')
    totals=defaultdict(lambda:defaultdict(Counter))
    logs=[]
    conditional=unavailable=0
    for row in records:
        seed=row['seed']
        d,_,truth=generate(seed,row['layout'])
        base=row['base']
        require(row['native']['zero']==[truth(x,'stable') for x in d['pool']+d['target']],'native baseline')
        require(row['native']['audit'] or all(v is None for v in base),'audit')
        unavailable+=int(all(x is None for x in base))
        for family in FAMILIES:
            rows=candidates(d['pool'],d['target'],base,family)
            plans=row['plans'][family]
            for k,expected in zip(('active','pair'),optima(rows)):
                require((plans[k]['cost'],plans[k]['calls'])==expected,'independent optimum')
            tree=plans['active']
            if 'index' in tree:
                conditional+=int(len({c.get('index') for c in tree['children']})>1)
            settings=list(worlds(d,truth,family))
            require(len(settings)==len(rows),'world count')
            checks=defaultdict(Counter)
            for j,values in enumerate(settings):
                require(all(x is None or x==y for x,y in zip(rows[j],values,strict=True)),'law mismatch')
                modes=['primary','inverted']+(['omitted'] if family=='threshold' else [])
                for mode in modes:
                    labels=values[12:]
                    if mode=='omitted':labels[0]^=1
                    result={}
                    for k in (POLICIES[::-1] if reverse else POLICIES):
                        response=execute(rows,plans[k],lambda i:values[i]^int(mode=='inverted'))
                        result[k]=response
                        calls=len(response['trace'])
                        c=Counter(cases=1,probes=calls,held=0,wrong=0,correct=0,
                                  contradictions=int(response['remaining']==0))
                        c['calls_'+str(calls)]+=1
                        for x,y in zip(response['answer'],labels,strict=True):
                            c['held' if x is None else 'correct' if x==y else 'wrong']+=1
                        c['loss']=6*c['wrong']+c['held']+.25*calls
                        if mode=='primary':
                            if family=='blind':require(response['answer'][0] is None,'unobservable release')
                            checks[k].update(c)
                            for key in (seed,family,row['layout']):totals[key][k].update(c)
                        totals[mode][k].update(c)
                    logs.append([row['seal'],family,j,mode,result])
            for k,c in checks.items():
                require(c['wrong']==0 and c['loss']*4==plans[k]['cost'] and
                        c['probes']==plans[k]['calls'],'trace accounting')
    def gap(s=None):
        def loss(k):return totals['primary'][k]['loss']-(totals[s][k]['loss'] if s else 0)
        return loss('pair')-loss('active')
    margins={str(s):gap(s) for s in sorted(set(s for s,l in JOBS))}
    return dict(results={k:v for k,v in totals.items() if isinstance(k,str)},conditional=conditional,
                no_native_agreement=unavailable,margin=gap(),leave_out=margins,
                passed=min([gap(),*margins.values()])>0,trace_digest=fingerprint(logs)),logs


if __name__=='__main__':
    reverse='--reverse' in sys.argv
    result,logs=score(load('reverse10.gz' if reverse else 'live10.gz'),reverse)
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(logs),mtime=0))
    print(json.dumps(result,indent=2,sort_keys=True))
