"""Reproducible multi-seed, held-out synthetic transfer assessment and ablation."""
import argparse
from pathlib import Path
import json
from collections import Counter
from julius.expansion import Curriculum,fresh_state,step,summarize
from expansion_fixture import generate


def run_trial(seed,budget):
    host=Curriculum(generate(seed))
    state=fresh_state(host,budget)
    while step(state,host):pass
    evaluation=host.evaluate(state['library'],budget)
    first_ids={r['id'] for r in state['trace'][0]['reviews'] if r['accepted']}
    first_library=[e for e in state['library'] if e['id'] in first_ids]
    evaluation['first_round_only']=host.score(host._holdout,first_library,'adaptive',budget,raw=True)
    return dict(seed=seed,library=state['library'],trace=state['trace'],
                scores={m:dict(summary=summarize(rows),tasks=rows) for m,rows in evaluation.items()})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--trials',type=int,default=12)
    p.add_argument('--seed',type=int,default=61311)
    p.add_argument('--budget',type=int,default=14000)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    if not 1<=a.trials<=40:p.error('trial count')
    trials=[]
    for i in range(a.trials):
        result=run_trial(a.seed+i,a.budget)
        trials.append(result)
        print('seed',result['seed'],'retained',len(result['library']),
              {m:x['summary']['correct'] for m,x in result['scores'].items()},flush=True)
    aggregate={}
    for mode in trials[0]['scores']:
        totals=Counter()
        for r in trials:totals.update(r['scores'][mode]['summary'])
        aggregate[mode]=dict(totals)
    out=dict(kind='synthetic held-out composition transfer; fixed family distribution',budget=a.budget,
             trials=a.trials,aggregate=aggregate,
             promotions={kind:sum(e['kind']==kind for t in trials for e in t['library']) for kind in ('numeric','grid')},
             rejected=sum(not r['accepted'] for t in trials for e in t['trace'] for r in e['reviews']),
             raw=trials)
    if a.out:a.out.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n',encoding='utf8')
    print(json.dumps({k:v for k,v in out.items() if k!='raw'},indent=2,sort_keys=True))


if __name__=='__main__':main()
