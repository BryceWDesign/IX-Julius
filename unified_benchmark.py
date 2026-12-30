"""Paired equal-work cooperative runtime / Digital NOS ablations, raw results retained."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from time import perf_counter
from julius.unified_store import UnifiedStore
from unified_fixture import make_fixture


def run_case(root,host,missions,oracle,policy,cache):
    path=root/(policy+('-cache' if cache else '-cold')+'.db')
    start=perf_counter()
    with UnifiedStore(path,cache=cache) as store:
        store.initialize(host,policy=policy,research_limit=8,per_source=3,internal_limit=2)
        store.submit(missions)
        report=store.run(host,steps=256,seconds=120)
        s=store.load()
    elapsed=perf_counter()-start
    outcomes={};counts=Counter()
    for name,m in s['missions'].items():
        expected=oracle[name];result=m['result']
        if result is None:outcomes[name]=dict(status='pending',expected=expected);counts['pending']+=1;continue
        if 'values' in expected:
            actual=[p['answer'] for p in result['predictions']]
            status=('correct' if actual==expected['values'] else 'withheld' if all(v is None for v in actual) else 'wrong')
        else:
            actual=result['status'];status='correct' if actual==expected['status'] else 'wrong'
        outcomes[name]=dict(status=status,expected=expected,actual=actual,completed_at=m['completed_at'],
                            request=m['request'],result=result,receipt=m['receipt'])
        counts[status]+=1
    complete=[m['completed_at']-m['submitted_at'] for m in s['missions'].values() if m['status']=='complete']
    return dict(arm=policy+('-cache' if cache else '-no-cache'),elapsed_seconds=elapsed,
        actions=s['actions'],mean_completion_action=mean(complete) if complete else None,
        last_completion_action=max(complete,default=None),counts=dict(counts),outcomes=outcomes,
        compute=s['compute'],lane_counts=report['lane_counts'],trace=s['trace'],
        research=report['research'],knowledge=report['knowledge'],expansion=report['expansion'],
        stop_reason=report['stop_reason'],library=s['expansion']['library'])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();records=[]
    with TemporaryDirectory() as t:
        for seed,profile in ((73115,'mixed'),(73116,'synthesis-heavy'),(73117,'knowledge-heavy')):
            root=Path(t)/str(seed);root.mkdir()
            h,missions,oracle=make_fixture(root/'sources',seed,profile)
            for policy,cache in (('fixed',False),('fixed',True),('adaptive',False),('adaptive',True)):
                r=run_case(root,h,missions,oracle,policy,cache)
                records.append(dict(seed=seed,profile=profile,**r))
                print(seed,profile,r['arm'],r['counts'],'actions',r['actions'],'mean',r['mean_completion_action'],
                      'hits',r['compute']['hits'],'seconds',round(r['elapsed_seconds'],3),flush=True)
    by={}
    for r in records:
        by.setdefault(r['arm'],[]).append(r)
    totals={}
    for arm,rows in by.items():
        counts=Counter()
        for r in rows:counts.update(r['counts'])
        totals[arm]=dict(counts=dict(counts),actions=sum(r['actions'] for r in rows),
                         mean_completion_action=mean(r['mean_completion_action'] for r in rows),
                         summed_wall_seconds=sum(r['elapsed_seconds'] for r in rows),
                         logical_candidates=sum(r['compute']['logical_candidates'] for r in rows),
                         executed_candidates=sum(r['compute']['executed_candidates'] for r in rows),
                         logical_fit_rows=sum(r['compute']['logical_fit_rows'] for r in rows),
                         executed_fit_rows=sum(r['compute']['executed_fit_rows'] for r in rows),
                         cache_hits=sum(r['compute']['hits'] for r in rows))
    equal={}
    for seed in {r['seed'] for r in records}:
        series=[r for r in records if r['seed']==seed]
        first={k:v['result'] for k,v in series[0]['outcomes'].items()}
        equal[str(seed)]=all(first=={k:v['result'] for k,v in r['outcomes'].items()} for r in series[1:])
    result=dict(summary=totals,semantic_results_identical=equal,records=records)
    a.out.write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(dict(summary=totals,semantic_results_identical=equal),indent=2))


if __name__=='__main__':main()
