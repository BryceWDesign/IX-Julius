"""Fresh test of source grouping with an explicitly higher budget."""
from collections import Counter,defaultdict
from random import Random
from pathlib import Path
import json,sys,gzip
from julius.core import require,canonical
from julius.live import parents
from julius.grouping import discover
from julius.growth import chain,Capability
from julius.reconstruct import INDEX
from study14 import apply,fit
from worlds14 import suite
from score13 import votes

SEEDS=range(144000,144012)


def prepare(s):
    source,tasks,_=suite(s)
    original=[t['train'] for block in source for t in block]
    perm=Random(s+500).sample(range(6),6)
    cohorts=[original[i] for i in perm]
    result=discover(cohorts)
    codes=dict(discovered=(result['first'],result['second']),
               shuffled=Capability(chain(cohorts[:3],cohorts[3:])).program(),
               ordered=Capability(chain(original[:3],original[3:])).program(),
               pooled=Capability(chain(cohorts,cohorts)).program())
    return dict(perm=perm,discovery=result,codes=codes),tasks


def trial(s,rev):
    info,tasks=prepare(s)
    codes=info['codes']
    out=[{k:fit(*apply(t,codes[k])) for k in (list(codes)[::-1] if rev else codes)}
         for t in (tasks[::-1] if rev else tasks)]
    return dict(seed=s,info=info,results=out[::-1] if rev else out)


def score(records):
    require([r['seed'] for r in records]==list(SEEDS),'inventory')
    counts=Counter()
    totals=defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
    for r in records:
        info,tasks=prepare(r['seed'])
        require(canonical(info)==canonical(r['info']),'source drift')
        d=info['discovery']
        require(d['partitions']==44685,'accounting')
        counts['correct_group']+=int({info['perm'][i] for i in d['group']}=={0,1,2})
        counts['unique']+=int(d['ties']==1)
        for j,(t,law,results) in enumerate(zip(tasks,list(suite(r['seed'])[2])[2:],r['results'],strict=True)):
            require(set(results)==set(info['codes']),'arms')
            for k,v in results.items():
                for reader,preds in votes(v).items():
                    c=Counter(correct=0,wrong=0,held=0)
                    for x,a in zip(t['target'],preds,strict=True):
                        c['held' if a is None else 'correct' if a==law[INDEX[x]] else 'wrong']+=1
                    c['loss']=c['held']+6*c['wrong']
                    totals['main' if j<3 else 'shift'][reader][k].update(c)
    return dict(counts=counts,totals=totals)


if __name__=='__main__':
    rev='--reverse' in sys.argv[4:]
    with parents(sys.argv[2:4]) as paths:
        sys.path[:0]=[str(paths[k]) for k in ('zero','vincent')]
        data=[trial(s,rev) for s in (list(SEEDS)[::-1] if rev else SEEDS)]
    if rev:data.reverse()
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(data),mtime=0))
    print(json.dumps(score(data),sort_keys=True,indent=2))
