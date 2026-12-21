"""Host evaluation. The learner never receives full-domain functions."""
from collections import Counter,defaultdict
from pathlib import Path
from functools import lru_cache
import sys,json,gzip
from julius.core import require,fingerprint,canonical
from julius.growth import mapping
from julius.reconstruct import DOMAIN,INDEX,catalog,transform
from worlds14 import suite,TASKS,SEEDS
from study14 import learn,programs,ARMS
from score13 import votes

ROOT=Path(__file__).resolve().parent
CONTROLS=('raw','tree','single','direct','mixed','pooled','parent','removed','sham')


def load(name):
    return json.loads(gzip.decompress((ROOT/name).read_bytes()))


@lru_cache(None)
def inverses():
    # Every individual edit is self-inverse. Build inverse indices explicitly.
    maps=[]
    for code in catalog():
        inverse=[None]*64
        for i,x in enumerate(DOMAIN):inverse[INDEX[transform(x,code)]]=i
        require(set(inverse)==set(range(64)),'bijection')
        maps.append(inverse)
    return maps


def width(values,inv):
    function=[values[i] for i in inv]
    return sum(any(function[i]!=function[i^bit] for i in range(64) if not i&bit)
               for bit in (1,2,4,8,16,32))


def recovered(points,values):
    return any(len({x[i]^v for x,v in zip(points,values,strict=True)})==1 for i in range(6))


def score(rows):
    require([r['seed'] for r in rows]==list(SEEDS),'inventory')
    scores=defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
    study=[]
    counts=Counter()
    for i,r in enumerate(rows):
        s=r['seed']
        source,tasks,laws=suite(s)
        record=learn(source)
        require(canonical(record)==canonical(r['learned']),'search drift')
        codes=programs(record,rows[(i+1)%len(rows)]['learned'])
        require(fingerprint([source,record,codes])==r['seal'],'freeze')
        reserved=set(tasks[0]['target'])
        require(len(reserved)==16 and all(set(t['target'])==reserved for t in tasks),'queries')
        for t in source[0]+source[1]+tasks:
            seen=[x for x,y in t['train']+t['audit']]
            require(len(seen)==len(set(seen)) and reserved.isdisjoint(seen),'leakage')
        a,b,*ys=laws
        parent,child=codes['chain']
        counts['first']+=recovered(mapping(codes['parent']),a)
        counts['second']+=recovered(mapping(codes['chain']),b)
        counts['second_after_bypass']+=recovered(mapping(codes['removed']),b)
        counts['reads_first']+=bool(child and parent and parent[0] in child[1:3])
        counts['same_sham']+=codes['chain']==codes['sham']
        require(mapping(codes['chain'])==codes['compiled'],'compiled map')
        require(len(set(codes['compiled']))==64,'chain bijection')
        for method,pair in record.items():
            work=sum(pair[k]['partitions'] for k in ('parent','child'))
            require(work==(59580 if method=='pooled' else 29790),'work accounting')
        inv=[0]*64
        for j,x in enumerate(codes['compiled']):inv[INDEX[x]]=j
        detail=dict(seed=s,program=codes['chain'],widths={})
        for name,t,y,results in zip(TASKS,tasks,ys,r['tests'],strict=True):
            minimum=min(width(y,m) for m in inverses())
            current=width(y,inv)
            detail['widths'][name]=[minimum,current]
            if name!='shift':
                counts['outside']+=minimum>2
                counts['compressed']+=minimum>2 and current<=2
            require(set(results)==set(ARMS),'arms')
            require(results['chain']==results['restored']==results['compiled'],'ablation drift')
            labels=[y[INDEX[x]] for x in t['target']]
            for k,v in results.items():
                for reader,values in votes(v).items():
                    c=Counter(correct=0,wrong=0,held=0)
                    for pred,label in zip(values,labels,strict=True):
                        c['held' if pred is None else 'correct' if pred==label else 'wrong']+=1
                    c['loss']=6*c['wrong']+c['held']
                    for g in ([name] if name=='shift' else [name,'main',s,'outside' if minimum>2 else 'inside']):
                        scores[g][reader][k].update(c)
        study.append(detail)
    def compare(drop=None):
        def loss(k):
            return scores['main']['combined'][k]['loss']-(scores[drop]['combined'][k]['loss'] if drop else 0)
        gaps={k:loss(k)-loss('chain') for k in CONTROLS+('pooled2','reverse')}
        return dict(gaps=gaps,passed=all(gaps[k]>0 for k in CONTROLS))
    checks={str(s):compare(s) for s in SEEDS}
    checks['all']=compare()
    return dict(records=study,counts=counts,checks=checks,passed=all(v['passed'] for v in checks.values()),
                results={k:v for k,v in scores.items() if isinstance(k,str)},digest=fingerprint(rows))


if __name__=='__main__':print(json.dumps(score(load(sys.argv[1])),sort_keys=True,indent=2))
