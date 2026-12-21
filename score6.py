"""Reconstruct countermodels as sets rather than the challenger's bit masks."""
import json,gzip,sys
from itertools import combinations,product
from collections import Counter,defaultdict
from pathlib import Path
from julius.core import require,canonical,fingerprint
from study6 import plan,POLICIES
from worlds6 import generate,SEEDS,LAYOUTS,WORLDS

def independent_regions():
    space=list(product((0,1),repeat=6))
    out=set()
    for size in range(1,6):
        for ids in combinations(range(6),size):
            groups=defaultdict(set)
            for x in space:groups[tuple(x[j] for j in ids)].add(x)
            out.update(map(frozenset,groups.values()))
    for center in space:
        for radius in (1,2):
            out.add(frozenset(x for x in space if sum(a==b for a,b in zip(center,x))>=6-radius))
    return out

def validate(r,regions):
    d,_,truth=generate(r['seed'],r['layout'])
    z=r['zero']
    observed={x for x,y in d['train']+d['audit']}
    pool=d['pool']
    target=set(d['target'])
    xs=[x for x,y in d['train']+d['audit']]+pool+d['target']
    require(len(set(xs))==64 and z['pre']['values']==[truth(x,'stable') for x in xs],'forecast')
    require(z['pre']['calls']>=128 and any(f[0]=='call' and f[1]==z['parent']
            for f in z['program']['features']),'parent reuse')
    require(fingerprint([d,z,r['vincent'],r['plan']])==r['seal'],'seal')
    require(canonical(plan(d,z,r['vincent']))==canonical(r['plan']),'plan')
    available=[g for g in regions if g.isdisjoint(observed)]
    relevant=[g for g in available if g & target]
    c=r['plan']['challenge']
    require((c['inventory'],c['consistent'],c['relevant'],c['untestable'])==
            (len(regions),len(available),len(relevant),sum(g.isdisjoint(pool) for g in relevant)),'counts')
    def rank(x):return sum(len(g & target) for g in available if x in g),sum(x in g for g in relevant)
    best=max(pool,key=rank)
    require(tuple(r['plan']['picks']['julius'])==best,'argmax')
    require(len(c['witnesses'])==rank(best)[1],'witness count')
    for w in c['witnesses']:
        group={x for j,x in enumerate(sorted(xs)) if w['mask']&(1<<j)}
        require(group in relevant and best in group and w['probe_value']==1-truth(best,'stable'),'witness')
        require(w['target_flips']==[[list(x),1-truth(x,'stable')] for x in sorted(group&target)],'target flips')
    require(set(r['cases'])==set(WORLDS),'worlds')
    used=set()
    for name,world in r['cases'].items():
        require(set(world['routes'])==set(POLICIES),'arms')
        require(world['labels']==[truth(x,name) for x in d['target']],'truth')
        for arm,key in world['routes'].items():
            used.add(key)
            rec=r['probes'][key]
            x=tuple(rec['x'])
            require(x in pool and list(x)==r['plan']['picks'][arm] and rec['y']==truth(x,name),'observation')
            require(rec['expected']==truth(x,'stable'),'monitor prediction')
            blocked=rec['expected']!=rec['y']
            require(rec['blocked']==blocked and rec['post']['values']==
                    ([None]*8 if blocked else z['pre']['values'][-8:]),'post-monitor')
    require(set(r['probes'])==used,'unused feedback')

def tally(rows):
    scores={k:{w:Counter(correct=0,wrong=0,withheld=0,withdrawals=0) for w in WORLDS}
            for k in (*POLICIES,'before')}
    for r in rows:
        for w,c in r['cases'].items():
            for arm in scores:
                rec=None if arm=='before' else r['probes'][c['routes'][arm]]
                pred=r['zero']['pre']['values'][-8:] if rec is None else rec['post']['values']
                s=scores[arm][w]
                s['withdrawals']+=int(bool(rec and rec['blocked']))
                s.update('withheld' if x is None else 'correct' if x==y else 'wrong'
                         for x,y in zip(pred,c['labels'],strict=True))
    return scores

def gate(scores):
    def correct(a):return sum(w['correct'] for w in a.values())
    j=scores['julius']
    return {k:(j['regional']['withdrawals']>a['regional']['withdrawals'] and
             j['harmless']['withdrawals']<=a['harmless']['withdrawals'] and
             correct(j)>=correct(a) and j['stable']['correct']==sum(j['stable'][t] for t in ('correct','withheld','wrong')))
             for k,a in scores.items() if k not in ('julius','before')}

def report(rows):
    require([(r['seed'],r['layout']) for r in rows]==[(s,l) for s in SEEDS for l in LAYOUTS],'case inventory')
    regions=independent_regions()
    for r in rows:validate(r,regions)
    totals=tally(rows)
    dropped={str(s):gate(tally([r for r in rows if r['seed']!=s])) for s in SEEDS}
    return dict(cases=len(rows),regions=len(regions),scores=totals,gate=gate(totals),leave_one_out=dropped,
      passed=all(all(d.values()) for d in [gate(totals),*dropped.values()]),
      by_layout={l:tally([r for r in rows if r['layout']==l]) for l in LAYOUTS},
      fallback={a:sum(r['plan']['fallback'][a] for r in rows) for a in ('julius','vincent','disagreement')},
      physical_checks=sum(len(r['probes']) for r in rows),
      untestable=sum(r['plan']['challenge']['untestable'] for r in rows),
      relevant=sum(r['plan']['challenge']['relevant'] for r in rows))

def load(path):return json.loads(gzip.decompress(Path(path).read_bytes()))
if __name__=='__main__':print(json.dumps(report(load(sys.argv[1])),sort_keys=True,indent=2))
