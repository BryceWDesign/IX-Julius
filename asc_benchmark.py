"""Reproducible synthetic evaluation of spontaneous research and matched-cap controls."""
from collections import Counter
from itertools import product
from random import Random
from time import perf_counter
import argparse
import json
from asc_fixture import fixture
from julius.core import canonical
from julius.asc import new_state,step,summary
from julius.asc_world import World
from julius.asc_models import fit_programs


def challenge(seed):
    """Different author-defined tasks; include deliberately unsupported structures."""
    rng=Random(seed)
    def split(kind,inputs,fn):
        xs=list(inputs);rng.shuffle(xs)
        rows=[[x,fn(x)] for x in xs[:44]]
        return {'kind':kind,'known':rows[:6],'pool':rows[6:28],'audit':rows[28:36],'holdout':rows[36:]}
    u=[[x] for x in range(-32,33)]
    pairs=[list(x) for x in product(range(-6,7),repeat=2)]
    grids=[];seen=set()
    while len(grids)<52:
        x=[[rng.randrange(4) for _ in range(3)] for _ in range(rng.choice((2,3,4)))]
        k=canonical(x)
        if k not in seen:seen.add(k);grids.append(x)
    concepts=[{'color':a,'form':b,'material':c} for a,b,c in
              product(('red','blue','green','gold'),('arch','disk','cube','bar'),('metal','wood','stone'))]
    return {'sources':{
        'quartic':split('numeric',u,lambda x:x[0]**4-2*x[0]*x[0]+1),
        'fifth-degree':split('numeric',u,lambda x:x[0]**5+1),
        'two-input-gap':split('numeric',pairs,lambda x:abs(x[0]-x[1])),
        'two-input-radial':split('numeric',pairs,lambda x:x[0]*x[0]+x[1]*x[1]),
        'grid-transpose-recolor':split('grid',grids,lambda x:[[3 if v==1 else v for v in row] for row in zip(*x)]),
        'grid-local-neighbor':split('grid',grids,lambda x:[[int((x[i][j]+x[i][(j+1)%len(row)])%2) for j in range(len(row))] for i,row in enumerate(x)]),
        'two-factor-concept':split('concept',concepts,lambda x:'active' if
                                   ((x['color'] in ('red','blue')) != (x['form'] in ('arch','disk'))) else 'inactive'),
    }}


def ambiguous(seed):
    """Deliberate one-query information-gain challenge, not a random benchmark."""
    rng=Random(seed)
    # Six positive observations leave abs(x)+2 and x+2 indistinguishable.
    known=[[[x],x+2] for x in (1,2,3,4,5,6)]
    positive=list(range(7,26));rng.shuffle(positive)
    pool=[[[x],x+2] for x in positive]+[[[-7],9]]
    rng.shuffle(pool)
    audit=[[[x],abs(x)+2] for x in (-8,-9,26,27,28,29)]
    held=[[[x],abs(x)+2] for x in (-1,-2,-3,-4,-5,-6,30,31)]
    return {'sources':{'ambiguous-scalar':{'kind':'numeric','known':known,'pool':pool,'audit':audit,'holdout':held}}}


def aggregate(rows):
    return {k:sum(r[k] for r in rows) for k in ('targets','correct','wrong','withheld')}


def run_case(doc,seed,mode,cap,expansion):
    fit_programs.cache_clear()
    w=World(doc)
    s=new_state(w,mode=mode,per_source=cap,internal_limit=expansion,seed=seed)
    start=perf_counter()
    while step(s,w):
        pass
    scores=w.score(s)
    world={k:v for k,v in scores.items() if not v['internal']}
    internal={k:v for k,v in scores.items() if v['internal']}
    return s,dict(seed=seed,mode=mode,expansion=expansion,summary=summary(s),
                  external=aggregate(list(world.values())),internal=aggregate(list(internal.values())),
                  sources=scores,trace=s['trace'],elapsed_seconds=perf_counter()-start)


def experiment(seeds,cap):
    records=[];initial=[];adverse=[];stress=[];info=[]
    for seed in seeds:
        doc=fixture(seed)
        w=World(doc)
        initial.append(aggregate(list(w.score(new_state(w,internal_limit=0),initial=True).values())))
        for mode in ('active','random','scheduled'):
            _,record=run_case(doc,seed,mode,cap,0)
            records.append(record)
        s,record=run_case(doc,seed,'active',cap,8)
        records.append(record)
        shifted,result=run_case(fixture(seed,adverse=True),seed,'active',cap,8)
        adverse.append({'seed':seed,'trace_identical':canonical(s['trace'])==canonical(shifted['trace']),
                        'normal_offset':record['sources']['scalar-offset'],
                        'shifted_offset':result['sources']['scalar-offset']})
        _,rec=run_case(challenge(seed+100000),seed,'active',cap,4);stress.append(rec)
        for mode in ('active','random','scheduled'):
            _,rec=run_case(ambiguous(seed),seed,mode,1,0)
            info.append(rec)
    modes={}
    for label,mode,exp in (('active','active',0),('random','random',0),('scheduled','scheduled',0),
                           ('expanding','active',8)):
        subset=[r for r in records if r['mode']==mode and r['expansion']==exp]
        metrics=Counter()
        for r in subset:
            for k in ('external_probes','internal_probes','self_generated_subjects','self_generated_compositions',
                      'self_generated_property_inquiries','validated_world_hypotheses','validated_simulation_hypotheses',
                      'retired_unresolved','rejected_hypotheses','unresolved_reviews','representation_switches','polynomial_discoveries',
                      'refuted_candidates','topic_switches','validation_labels','steps'):
                metrics[k]+=r['summary'][k]
        modes[label]={'external':aggregate([r['external'] for r in subset]),
                      'internal':aggregate([r['internal'] for r in subset]),'activity':dict(metrics)}
    return {'seeds':seeds,'per_source_cap':cap,'initial_external':aggregate(initial),
            'main':modes,'records':records,'adverse':adverse,
            'challenge_external':aggregate([r['external'] for r in stress]),
            'challenge_internal':aggregate([r['internal'] for r in stress]),'challenge_records':stress,
            'information_gain':{mode:aggregate([r['external'] for r in info if r['mode']==mode]) for mode in ('active','random','scheduled')},
            'information_gain_records':info}


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--seeds',type=int,nargs='+',default=[13,97,241,1877,20261229])
    p.add_argument('--per-source',type=int,default=8)
    a=p.parse_args()
    print(json.dumps(experiment(a.seeds,a.per_source),indent=2,sort_keys=True))
