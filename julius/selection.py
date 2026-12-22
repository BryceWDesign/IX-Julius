"""Select one numeric policy by training-only out-of-fold predictions."""
from itertools import combinations
from random import Random
from .continual import candidates, refine, consensus
from .factors import graph_fit
from .plastic import Plastic, Ridge

STRATEGIES = ('threshold','pair','linear','quadratic','neural','agreement')
MARGIN = .45


def features(x, degree):
    v = [a/6 for a in x]
    if degree==2:
        return v+[a*b for i,a in enumerate(v) for b in v[i:]]
    return v


def pair_model(rows):
    result = {}
    for i,j in combinations(range(6),2):
        g = graph_fit([(x[i]+6,x[j]+19,2*y-1) for x,y in rows])
        if g is not None:
            result[i,j]=g
    return result


def pair_vote(graphs,x):
    votes=set()
    for (i,j),g in graphs.items():
        a,b=g.get(x[i]+6),g.get(x[j]+19)
        if a is None or b is None or a[0]!=b[0]:
            return None
        votes.add(int(a[1]==b[1]))
    return votes.pop() if len(votes)==1 else None


def signed(v):
    return 0. if v is None else 2.*v-1.


def combine(scores):
    """At least two confident voters with no confident opposition."""
    votes=[v for v in scores if abs(v)>=MARGIN]
    if len(votes)<2 or min(votes)<0<max(votes):
        return 0.
    return min(votes,key=abs)


def predict(rows, inputs, size, only=None):
    if only is not None and only not in (*STRATEGIES,'abstain'):
        raise ValueError('unknown strategy')
    if only=='abstain':
        return {'abstain':[0.]*len(inputs)}
    out={}
    needed=STRATEGIES if only in (None,'agreement') else (only,)
    if 'threshold' in needed:
        rules=list(refine(candidates(),rows))
        out['threshold']=[signed(consensus(rules,x)) for x in inputs]
    if 'pair' in needed:
        graphs=pair_model(rows)
        out['pair']=[signed(pair_vote(graphs,x)) for x in inputs]
    for degree,name in enumerate(('linear','quadratic'),1):
        if name in needed:
            model=Ridge([features(x,degree) for x,y in rows],[2*y-1 for x,y in rows])
            out[name]=[model.score(features(x,degree)) for x in inputs]
    if 'neural' in needed:
        model=Plastic(rows,size=size)
        out['neural']=[model.score(x) for x in inputs]
    if 'agreement' in needed:
        out['agreement']=[combine(col) for col in zip(*out.values(),strict=True)]
    return out if only is None else {only:out[only]}


def partitions(rows):
    shuffled=sorted(rows)
    Random(701).shuffle(shuffled)
    for k in range(3):
        yield ([p for i,p in enumerate(shuffled) if i%3!=k],shuffled[k::3])


def choose(tally):
    # Minimize loss relative to withholding all. Break ties by error count
    # and fixed method order, never by audit outcomes.
    best='abstain'
    best_key=(0,0)
    for name in STRATEGIES:
        rec=tally[name]
        key=(rec['correct']-5*rec['wrong'],-rec['wrong'])
        if key>best_key and rec['correct']>=3:
            best,best_key=name,key
    return best


def select(rows,size=999):
    if not 10<=len(rows)<=80 or len({tuple(x) for x,y in rows})!=len(rows):
        raise ValueError('expected 10-80 distinct training inputs')
    tally={k:dict(correct=0,wrong=0,held=0) for k in STRATEGIES}
    for fit,validation in partitions(rows):
        scores=predict(fit,[x for x,y in validation],size)
        for key,values in scores.items():
            for s,(_,y) in zip(values,validation,strict=True):
                outcome='held' if abs(s)<MARGIN else 'correct' if int(s>0)==y else 'wrong'
                tally[key][outcome]+=1
    return choose(tally),tally
