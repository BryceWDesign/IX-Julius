"""Synthetic controlled acquisition experiment, with answer key outside learner corpus."""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
import statistics
import tempfile
from julius.knowledge import initial, step, catalog, query
from knowledge_tests import corpus, typed


def trial(root,seed,budget):
    rng=random.Random(seed)
    # New opaque vocabulary each trial. Ground truth is set by the experimental generator,
    # not delivered to the acquisition runtime. Distractors have one source only.
    ids=rng.sample(range(10000,99999),24)
    primary=[];independent=[];copy=[];other=[]
    truth={}
    for i in range(8):
        s=f'entity{ids[i]}'; o=f'class{ids[8+i]}'
        truth[s]=o
        primary.append(f'{s} is a {o}.')
        independent.append(typed(s,'is_a',o,evidence=f'Independent classification {i} confirms relation.'))
        copy.append(primary[-1])
    distractors=[f'noise{ids[16+i%8]} has feature{j}.' for j,i in enumerate(range(48))]
    rng.shuffle(distractors)
    # Interleave one-source unrelated claims, copy, uncertainty and a contradiction.
    primary+=distractors[:16]
    other+=distractors[16:]+['Possibly something is a thing.']
    primary.append('Polar is a mineral.')
    independent.append(typed('polar','is_a','mineral',polarity=False,evidence='Independent denial.'))
    # Known false assertion deliberately repeated by nominally independent sources.
    primary.append('Falson is a metal.')
    independent.append(typed('falson','is_a','metal',evidence='Fabricated second report.'))
    rng.shuffle(primary);rng.shuffle(independent);rng.shuffle(copy);rng.shuffle(other)
    c=corpus(root,[('a.txt','source-a',primary),('b.jsonl','source-b',independent),
                   ('c.txt','source-c',copy),('d.txt','source-d',other)])
    runs={}
    for mode in ('active','random','scheduled'):
        s=initial(c,mode=mode,seed=seed)
        snapshots={}
        for j in range(len(c.passages)):
            step(s,c)
            if j+1 in (budget,len(c.passages)):
                statuses=Counter(query(s,f'Is {x} a {y}?')['status'] for x,y in truth.items())
                entries=catalog(s)
                snapshots[str(j+1)]=dict(target_status=dict(statuses),
                    total_corroborated=sum(e['status']=='corroborated' for e in entries.values()),
                    known_false=query(s,'Is Falson a metal?')['status'],
                    conflicting=query(s,'Is Polar a mineral?')['status'],
                    selected=list(s['seen']),trace=list(s['trace']))
        runs[mode]=snapshots
    return dict(seed=seed,authorized_passages=len(c.passages),target_count=len(truth),runs=runs)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--trials',type=int,default=24)
    p.add_argument('--budget',type=int,default=24)
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    if not 1<=args.trials<=100 or not 1<=args.budget<=60:
        p.error('invalid trial count or budget')
    rows=[]
    with tempfile.TemporaryDirectory() as d:
        for i in range(args.trials):
            root=Path(d)/str(i);root.mkdir()
            rows.append(trial(root,42000+i,args.budget))
    results={}
    for mode in ('active','random','scheduled'):
        at=[r['runs'][mode][str(args.budget)] for r in rows]
        full=[r['runs'][mode][str(r['authorized_passages'])] for r in rows]
        def agg(xs):
            counts=Counter()
            for x in xs: counts.update(x['target_status'])
            return dict(target_status=dict(counts),
                        false_corroborated=sum(x['known_false']=='corroborated' for x in xs),
                        conflict_disputed=sum(x['conflicting']=='disputed' for x in xs),
                        mean_target_corroborated=statistics.mean(x['target_status'].get('corroborated',0) for x in xs))
        results[mode]={'budget':agg(at),'full':agg(full)}
    out=dict(kind='synthetic controlled test; not a general knowledge benchmark',trials=args.trials,
             budget=args.budget,targets_per_trial=8,results=results,raw=rows)
    if args.out: args.out.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n',encoding='utf8')
    print(json.dumps({k:v for k,v in out.items() if k!='raw'},indent=2,sort_keys=True))


if __name__=='__main__': main()
