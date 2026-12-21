"""Scorer sees hidden labels only after all native outputs have been committed."""
from collections import Counter,defaultdict
from pathlib import Path
import gzip,json,sys
from julius.core import canonical,require,fingerprint
from julius.reconstruct import DOMAIN,catalog,transform
from study13 import ARMS,choices,schedule
from worlds13 import suite,SEEDS,NAMES

ROOT=Path(__file__).resolve().parent
CONTROLS=('raw','tree','fixed','cold','sham')


def load(path):
    return json.loads(gzip.decompress((ROOT/path).read_bytes()))


def votes(record):
    z,v=record['zero'],record['vincent']
    require(len(z)==len(v)==16,'target batch')
    require(record['admitted'] or z==[None]*16,'Zero gate')
    require(record['audit'] or v==[None]*16,'Vincent gate')
    require(all(x is None or (type(x) is int and x in (0,1)) for x in z+v),'prediction')
    return dict(zero=z,vincent=v,agreement=[a if a==b else None for a,b in zip(z,v)],
                combined=[b if a is None else a if b is None or a==b else None for a,b in zip(z,v)])


def score(rows):
    require([r['seed'] for r in rows]==list(SEEDS),'inventory')
    totals=defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
    counts=Counter()
    records=[]
    for i,r in enumerate(rows):
        source,offers,labels,latent=suite(r['seed'])
        hidden=set(offers[0]['target'])
        require(len(hidden)==16 and all(not hidden.intersection(x for x,y in t['train']+t['audit'])
                for t in source+offers),'hidden input leak')
        rep=schedule(source,r['source'])
        require(canonical(rep)==canonical(r['representation']) and
                fingerprint([source,r['source'],rep])==r['seal'],'source evidence')
        sham=rows[(i+1)%len(rows)]['representation']
        code=catalog()[rep['selected']]
        found=any(len({transform(x,code)[k]^y for x,y in zip(DOMAIN,latent)})==1 for k in range(6))
        counts['recovered']+=found
        counts['activated']+=rep['enabled']
        counts['source_zero_admitted']+=sum(v['admitted'] for v in r['source'])
        counts['source_vincent_audit']+=sum(v['audit'] for v in r['source'])
        counts['source_partitions']+=rep['partitions']
        counts['unique_best']+=rep['ties']==1
        per_seed=dict(seed=r['seed'],recovered=found,selected=code,ties=rep['ties'])
        for j,(name,offer,y,test) in enumerate(zip(NAMES,offers,labels,r['tests'],strict=True)):
            codes,cold,pooled=choices(source,offer,rep,sham)
            require(canonical([codes,cold,pooled])==canonical([test['codes'],test['cold'],test['pooled']]),'selection')
            counts['cold_partitions']+=cold['partitions']
            counts['pooled_partitions']+=pooled['partitions']
            counts['sham_same']+=codes['sham']==codes['transfer']
            results=test['results']
            require(set(results)==set(ARMS) and results['removed']==results['raw'] and
                    results['restored']==results['transfer'],'ablation')
            for k,v in results.items():
                for reader,preds in votes(v).items():
                    c=Counter(correct=0,wrong=0,held=0)
                    for a,b in zip(preds,y,strict=True):
                        c['held' if a is None else 'correct' if a==b else 'wrong']+=1
                    c['loss']=c['held']+6*c['wrong']
                    for g in ([name,'main',r['seed']] if j<3 else [name,'shifts']):
                        totals[g][reader][k].update(c)
        records.append(per_seed)
    def compare(drop=None):
        def metric(k,f):
            return totals['main']['combined'][k][f]-(totals[drop]['combined'][k][f] if drop else 0)
        gaps={k:metric(k,'loss')-metric('transfer','loss') for k in CONTROLS+('pooled',)}
        return dict(gaps=gaps,passed=min(gaps[k] for k in CONTROLS)>0 and
                    metric('transfer','wrong')<=metric('cold','wrong'))
    checks={str(s):compare(s) for s in SEEDS}
    checks['all']=compare()
    return dict(counts=counts,records=records,checks=checks,passed=all(v['passed'] for v in checks.values()),
                results={g:v for g,v in totals.items() if isinstance(g,str)},digest=fingerprint(rows))


if __name__=='__main__':
    print(json.dumps(score(load(sys.argv[1])),sort_keys=True,indent=2))
