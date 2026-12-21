"""Post-primary study. Reorder by observed roughness, not source identity."""
from random import Random
from collections import Counter,defaultdict
from pathlib import Path
import sys,json,gzip
from julius.core import require,canonical
from julius.growth import chain,Capability
from julius.sequence import infer,simple
from julius.live import parents
from worlds14 import suite,TASKS
from study14 import apply,fit
from score13 import votes
from julius.reconstruct import INDEX,DOMAIN

FRESH=range(142000,142010)


def prepare(s):
    source,tasks,laws=suite(s)
    truths=list(laws)[2:]
    cohorts=[t['train'] for t in source[0]+source[1]]
    rng=Random(s+200)
    perm=rng.sample(range(6),6)
    mixed=[cohorts[i] for i in perm]
    order,inferred=infer(mixed)
    records=dict(ordered=chain(cohorts[:3],cohorts[3:]),shuffled=chain(mixed[:3],mixed[3:]),inferred=inferred)
    codes={k:Capability(v).program() for k,v in records.items()}
    codes['raw']=((),())
    jobs=[]
    for name,t,y in zip(TASKS,tasks,truths,strict=True):
        unused=sorted(set(DOMAIN)-set(t['target'])-{x for x,v in t['train']+t['audit']})
        extra=[(x,y[INDEX[x]]) for x in rng.sample(unused,16)]
        for n in (16,32):
            task=dict(t,train=t['train']+extra[:n-16])
            require(set(task['target']).isdisjoint(x for x,_ in task['train']+task['audit']),'reserved')
            plans=dict(codes,guard=codes['raw' if simple(task['train']) else 'inferred'])
            jobs.append((name,n,task,plans))
    return dict(records=records,order=order,permutation=perm),jobs


def trial(s,rev):
    prepared,jobs=prepare(s)
    results=[]
    for name,n,t,plans in (jobs[::-1] if rev else jobs):
        data={k:fit(*apply(t,plans[k])) for k in (list(plans)[::-1] if rev else plans)}
        results.append(data)
    return dict(seed=s,prepared=prepared,results=results[::-1] if rev else results)


def score(rows):
    require([r['seed'] for r in rows]==list(FRESH),'inventory')
    totals=defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
    groups=Counter()
    for row in rows:
        s=row['seed']
        prepared,jobs=prepare(s)
        require(canonical(prepared)==canonical(row['prepared']),'ordering')
        perm=prepared['permutation']
        groups['ordered_by_heuristic']+=int(all(perm[i]<3 for i in prepared['order'][:3]))
        groups['ordered_by_chance']+=int(all(i<3 for i in perm[:3]))
        labels=list(suite(s)[2])[2:]
        for (name,n,t,plans),outputs in zip(jobs,row['results'],strict=True):
            group=str(n)+('_shift' if name=='shift' else '_main')
            require(set(outputs)==set(plans),'arms')
            require(outputs['guard']==outputs['raw' if simple(t['train']) else 'inferred'],'guard drift')
            for k,result in outputs.items():
                for reader,preds in votes(result).items():
                    c=Counter(held=0,correct=0,wrong=0)
                    for x,v in zip(t['target'],preds,strict=True):
                        c['held' if v is None else 'correct' if v==labels[TASKS.index(name)][INDEX[x]] else 'wrong']+=1
                    c['loss']=c['held']+6*c['wrong']
                    totals[group][reader][k].update(c)
    return dict(groups=groups,totals=totals)


if __name__=='__main__':
    rev='--reverse' in sys.argv[4:]
    with parents(sys.argv[2:4]) as paths:
        sys.path[:0]=[str(paths[k]) for k in ('zero','vincent')]
        data=[trial(s,rev) for s in (list(FRESH)[::-1] if rev else FRESH)]
    if rev:data.reverse()
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(data),mtime=0))
    print(json.dumps(score(data),sort_keys=True,indent=2))
