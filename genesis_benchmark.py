"""Reproducible equal-observation controls. No protected labels enter training."""
import argparse
import json
from time import perf_counter
from genesis_fixture import fixture
from julius.genesis import MODES, new_state, step, summary, forecast
from julius.genesis_aegis import World
from julius.genesis_models import DEFAULT, predict, fits


def aggregate(results):
    result={k:sum(x[k] for x in results) for k in ('targets','correct','wrong','withheld','brier_sum')}
    result['brier']=result['brier_sum']/result['targets']
    return result


def experiment(seeds, per_source):
    records=[]
    for seed in seeds:
        host=World(fixture(seed))
        for mode in MODES:
            fits.cache_clear()
            start=perf_counter()
            s=new_state(host,mode,per_source,seed)
            while step(s,host):
                pass
            metrics=host.evaluate(s,lambda rows:forecast(s,rows))
            record=dict(seed=seed,mode=mode,summary=summary(s),
                        metrics=aggregate(list(metrics.values())),sources=metrics,trace=s['trace'],
                        elapsed_seconds=perf_counter()-start)
            if mode in ('baseline','independent'):
                control=host.evaluate(s,lambda rows:forecast(s,rows),audit_as_training=True)
                record['audit_as_training']=aggregate(list(control.values()))
            if mode=='genesis':
                # Fresh independent sources: identical allowed labeled rows for both priors.
                follow=fixture(seed+1000000)
                fresh=World(follow)
                fs=new_state(fresh,per_source=per_source)
                for name,r in fs['sources'].items():
                    r['rows'].extend(follow['sources'][name]['pool'][:per_source])
                a=fresh.evaluate(fs,lambda rows:predict(rows,DEFAULT))
                b=fresh.evaluate(fs,lambda rows:predict(rows,s['prior']))
                record['fresh_transfer']={'fixed':aggregate(list(a.values())),
                                          'learned':aggregate(list(b.values()))}
            records.append(record)
    totals={}
    for mode in MODES:
        found=[r for r in records if r['mode']==mode]
        totals[mode]=dict(aggregate([r['metrics'] for r in found]),
                          steps=sum(r['summary']['steps'] for r in found),
                          promotions=sum(r['summary']['promotions'] for r in found),
                          reviews=sum(r['summary']['reviews'] for r in found),
                          refutations=sum(r['summary']['refutations'] for r in found),
                          topic_switches=sum(r['summary']['topic_switches'] for r in found),
                          elapsed_seconds=sum(r['elapsed_seconds'] for r in found))
    transfer={k:aggregate([r['fresh_transfer'][k] for r in records if r['mode']=='genesis'])
              for k in ('fixed','learned')}
    label_controls={mode:aggregate([r['audit_as_training'] for r in records if r['mode']==mode])
                    for mode in ('baseline','independent')}
    return dict(seeds=seeds,per_source=per_source,totals=totals,fresh_transfer=transfer,
                label_budget_controls=label_controls,records=records)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--seeds',nargs='+',type=int,default=[20261229,291,713,1201,3209])
    p.add_argument('--per-source',type=int,default=12)
    args=p.parse_args()
    print(json.dumps(experiment(args.seeds,args.per_source),indent=2,sort_keys=True))
