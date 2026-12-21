"""Independent readout controls, representability certificates and held-out scoring."""
from collections import Counter,defaultdict
from itertools import combinations
from pathlib import Path
import gzip,json,sys
from julius.core import canonical,require,fingerprint
from julius.reconstruct import DOMAIN,INDEX
from julius.operation import decide,Operation
from study16 import ARMS
from worlds16 import SEEDS,KINDS,suite
from score13 import votes

ROOT=Path(__file__).resolve().parent
CONTROLS=('raw','tree','legacy','sham','projection')


def load(name):
    return json.loads(gzip.decompress((ROOT/name).read_bytes()))


def direct(t,op,width):
    def values(x):return x+(op(x),) if op else x
    train=[(values(x),y) for x,y in t['train']]
    checks=0
    for size in range(1,width+1):
        for cols in combinations(range(len(train[0][0])),size):
            checks+=1
            def key(x):return tuple(x[i] for i in cols)
            table={}
            for x,y in train:
                if table.setdefault(key(x),y)!=y:break
            else:
                valid=all(table.get(key(values(x)))==y for x,y in t['audit'])
                return dict(admitted=valid,checks=checks,
                            preds=[table.get(key(values(x))) if valid else None for x in t['target']])
    return dict(admitted=False,checks=checks,preds=[None]*len(t['target']))


def score(rows):
    require([(r['seed'],r['kind']) for r in rows]==[(s,k) for s in SEEDS for k in KINDS],'inventory')
    totals=defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
    stats=defaultdict(Counter)
    certificates=[]
    for r in rows:
        s,k=r['seed'],r['kind']
        src,tasks,truth=suite(s,k)
        d=decide(src)
        other=decide(suite(SEEDS[(SEEDS.index(s)+1)%len(SEEDS)],'novel')[0])['op']
        require(canonical([d,other])==canonical([r['decision'],r['sham']]),'feature drift')
        require(fingerprint([src,d,other])==r['seal'],'receipt')
        held=set(tasks[0]['target'])
        require(len(held)==16 and all(set(t['target'])==held for t in tasks) and
                all(not held.intersection(x for x,y in t['train']+t['audit']) for t in src+tasks),'reserve')
        c=stats[k]
        c[d['search']['status']]+=1
        for field in ('proposals','projections'):c[field]+=d['search'][field]
        c['legacy_paths']+=d['base']['work']
        op=Operation(d['op']) if d['op'] else None
        feature,*labels=truth()
        if op:
            c['recovered']+=int(list(op.compile())==feature)
            c['four_inputs']+=int(len(d['op']['cols'])==4)
            c['sham_available']+=int(other is not None)
        if k=='novel':
            counts=[sum(y) for y in labels[:2]]
            require(all(v%16 for v in counts),'representability claim')
            certificates.append(dict(seed=s,positive_counts=counts,feature_ones=sum(feature),
                                     selected=d['op'],status=d['search']['status']))
        for i,(t,y,record) in enumerate(zip(tasks,labels,r['tasks'],strict=True)):
            v=record['vincent']
            z=record['zero']
            require(set(z)==set(ARMS) and z['legacy']==z['removed'] and
                    z['extended']==z['compiled']==z['restored'],'ablation')
            if not op:require(z['extended']==z['legacy'],'fallback')
            independent=dict(projection=direct(t,None,5),same_feature=direct(t,op,2))
            target=[y[INDEX[x]] for x in t['target']]
            if k=='novel' and i<2:
                for arm,item in independent.items():c[arm+'_checks']+=item['checks']
                for arm in ('tree','legacy','extended'):
                    c[arm+'_checks']+=z[arm]['work']['candidates']
                c['admitted_uses_port']+=int(z['extended']['admitted'] and
                                    ['raw',2,0] in z['extended']['program']['features'])
            for arm,reader in {**z,**independent}.items():
                pair=dict(zero=reader['preds'],admitted=reader['admitted'],vincent=v['preds'],audit=v['audit'])
                for name,preds in votes(pair).items():
                    outcome=Counter(correct=0,held=0,wrong=0)
                    for a,b in zip(preds,target,strict=True):
                        outcome['held' if a is None else 'correct' if a==b else 'wrong']+=1
                    outcome['loss']=6*outcome['wrong']+outcome['held']
                    groups=[k] if i<2 else [k+'_shift']
                    if k=='novel' and i<2:groups.extend([s,('and','or')[i]])
                    for g in groups:totals[g][name][arm].update(outcome)
    def gaps(drop=None):
        def loss(a):
            return totals['novel']['combined'][a]['loss']-(totals[drop]['combined'][a]['loss'] if drop else 0)
        return {a:loss(a)-loss('extended') for a in (*CONTROLS,'same_feature')}
    margins={str(s):gaps(s) for s in SEEDS}
    margins['all']=gaps()
    passed=(all(v[a]>0 for v in margins.values() for a in CONTROLS)
            and stats['novel']['recovered']==stats['novel']['accepted']
            and all(not stats[k]['accepted'] for k in ('unrelated','corrupt')))
    return dict(results={g:t for g,t in totals.items() if isinstance(g,str)},certificates=certificates,
                profiles=stats,margins=margins,passed=passed,digest=fingerprint(rows))


if __name__=='__main__':
    data=load(sys.argv[1])
    if '--reverse' in sys.argv[2:]:data.reverse()
    print(json.dumps(score(data),indent=2,sort_keys=True))
