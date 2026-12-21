"""Train, freeze, and transfer without evaluator labels."""
import gzip,sys
from pathlib import Path
from julius.live import parents
from julius.core import canonical,require,fingerprint
from julius.reconstruct import transform,learn,search,catalog,Representation
from worlds13 import SEEDS,suite

ARMS=('raw','tree','fixed','cold','pooled','sham','transfer','removed','restored')


def fit(task,code,tree=False):
    from ix_zero.lifecycle_v10 import Lifecycle,Grant
    from vincent.factorization import investigate_factorization
    life=Lifecycle(raw_only=tree)
    def grant(tag,x,y=None):
        return Grant(tag,2,lambda i,j:x[3*i+j],None if y is None else lambda:y)
    def cohort(name):
        return [(transform(x,code),y) for x,y in task[name]]
    train,audit=cohort('train'),cohort('audit')
    targets=[transform(x,code) for x in task.get('target',[])]
    def grants(name,data):
        return [grant(name+str(i),x,y) for i,(x,y) in enumerate(data)]
    result=life.acquire_round({'task':(2,grants('t',train),grants('a',audit))})['task']
    z=[life.predict('task',grant('q'+str(i),x))['value'] for i,x in enumerate(targets)]
    def rows(data):return [dict(x=x,y=y) for x,y in data]
    v=investigate_factorization(dict(factorization=dict(channels=6,observations=rows(train),
                               audit=rows(audit),queries=targets,eligible=[])))
    vin=[p['audited'] for p in v['predictions']]
    return dict(zero=z,admitted=result['tool'] is not None,vincent=vin,audit=v['audit_pass'],
                fits=v['fit_count'],truncated=v['search_truncated'],zwork=result['work'],vwork=v['work'])


def schedule(source,records):
    data=[t['train'] for t in source]
    failures=[not v['admitted'] for v in records]
    return learn(data,failures)


def choices(source,offer,rep,sham):
    cold=search([offer['train']])
    pooled=search([t['train'] for t in source]+[offer['train']])
    view=Representation(rep)
    codes=dict(raw=(),tree=(),fixed=(0,1,2,8),cold=catalog()[cold['index']],
               pooled=catalog()[pooled['index']],sham=catalog()[sham['selected']],transfer=view.code())
    view.remove()
    codes['removed']=view.code()
    view.restore(rep)
    codes['restored']=view.code()
    return codes,cold,pooled


def run(reverse):
    seeds=list(SEEDS)
    source_bank={}
    for s in (seeds[::-1] if reverse else seeds):
        source=suite(s)[0]
        records=[fit(task,()) for task in source]
        source_bank[s]=(records,schedule(source,records))
    cases=[]
    for s in (seeds[::-1] if reverse else seeds):
        source,offers,_,_=suite(s)
        records,rep=source_bank[s]
        sham=source_bank[seeds[(seeds.index(s)+1)%len(seeds)]][1]
        tests=[]
        for offer in (offers[::-1] if reverse else offers):
            codes,cold,pooled=choices(source,offer,rep,sham)
            # Fresh native refits even for identical codes, including both ablations.
            results={k:fit(offer,codes[k],k=='tree') for k in (ARMS[::-1] if reverse else ARMS)}
            require(results['removed']==results['raw'] and results['restored']==results['transfer'],'ablation')
            tests.append(dict(cold=cold,pooled=pooled,codes=codes,results=results))
        cases.append(dict(seed=s,source=records,representation=rep,seal=fingerprint([source,records,rep]),
                          tests=tests[::-1] if reverse else tests))
    return cases[::-1] if reverse else cases

if __name__=='__main__':
    with parents(sys.argv[2:4]) as paths:
        sys.path[:0]=[str(paths[k]) for k in ('zero','vincent')]
        cases=run('--reverse' in sys.argv[4:])
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(cases),mtime=0))
