"""Fresh streams with disjoint reserved points and a deliberately mismatched context."""
from collections import Counter,defaultdict
from pathlib import Path
import gzip,json,sys
from julius.core import canonical,require
from julius.live import parents
from julius.adapt import Selector
from julius.recency import Recent
from study15 import apply
from study13 import fit
from score13 import votes
from worlds15 import suite,order

FRESH=range(152000,152010)
REGIMES=('ordered','shuffled','mismatch')


def trial(s,regime,rev=False,saved=None):
    agents=dict(recent=Recent(),direct=Recent(False),original=Selector(),raw=None)
    units=suite(s)
    records=[]
    for pos,j in enumerate(order(s,regime=='shuffled')):
        data=units[j][0]
        idx=(j+1)%len(units) if regime=='mismatch' else j
        task=units[idx][1]
        selected={k:a.decide(data) for k,a in agents.items() if a is not None}
        results={}
        for k in (list(agents)[::-1] if rev else agents):
            path=() if k=='raw' else selected[k]['selected']
            results[k]=fit(apply(task,path),()) if saved is None else saved['records'][pos]['results'][k]
        records.append(dict(index=j,target=idx,plans=selected,results=results))
    return dict(seed=s,regime=regime,records=records)


def score(rows):
    require([(r['seed'],r['regime']) for r in rows]==[(s,g) for s in FRESH for g in REGIMES],'inventory')
    counts=defaultdict(lambda:defaultdict(Counter))
    for r in rows:
        s,g=r['seed'],r['regime']
        require(canonical(trial(s,g,saved=r))==canonical(r),'decision replay')
        units=suite(s)
        for item in r['records']:
            labels=units[item['target']][2]
            for k,v in item['results'].items():
                c=Counter(correct=0,wrong=0,held=0,work=0,depth3=0)
                if k!='raw':
                    p=item['plans'][k]
                    c['work']=p['work']
                    c['depth3']=int(len(p['selected'])==3)
                for y,a in zip(labels,votes(v)['combined'],strict=True):
                    c['held' if a is None else 'correct' if y==a else 'wrong']+=1
                c['loss']=c['held']+6*c['wrong']
                counts[g][k].update(c)
    return counts


if __name__=='__main__':
    jobs=[(s,g) for s in FRESH for g in REGIMES]
    rev='--reverse' in sys.argv[4:]
    with parents(sys.argv[2:4]) as paths:
        sys.path[:0]=[str(paths[k]) for k in ('zero','vincent')]
        rows=[trial(s,g,rev) for s,g in (jobs[::-1] if rev else jobs)]
    if rev:rows.reverse()
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(rows),mtime=0))
    print(json.dumps(score(rows),sort_keys=True,indent=2))
