"""Bounded two-step inquiry over finite candidate explanations. No evaluator imports."""
from functools import lru_cache
from itertools import combinations
from random import Random
from .core import require,normalize,fingerprint

POLICIES=('none','random','first','pair','greedy','active')


def candidates(pool,target,base,family):
    """Post-calibration changes relative to an agreed baseline. Unknown targets stay unknown."""
    xs=tuple(pool)+tuple(target)
    require(len(pool)==12 and len(target)==8 and len(base)==20,'shape')
    xs=tuple(normalize('bits',x) for x in xs)
    require(len(set(xs))==20,'overlap')
    require(all(v is None or (type(v) is int and v in (0,1)) for v in base),'prediction')
    require(family in ('threshold','radius','blind'),'family')
    if family=='radius':
        ranks=[sum(i!=j for i,j in zip(x,xs[0])) for x in xs]
        cuts=range(8)
    else:
        ranks=[4*x[0]+2*x[1]+x[2] for x in xs]
        cuts=range(9)
    return tuple(tuple(None if b is None else b^int(r>=cut)^int(extra and i==12)
                       for i,(r,b) in enumerate(zip(ranks,base)))
                 for cut in cuts for extra in (range(2) if family=='blind' else range(1)))


def consensus(rows):
    return tuple(col[0] if len(set(col))==1 else None for col in zip(*(r[12:] for r in rows)))


def plan(rows,policy,budget=2):
    require(policy in POLICIES and type(budget) is int and 0<=budget<=2,'policy/budget')
    require(type(rows) is tuple and 1<=len(rows)<=32 and all(type(r) is tuple and len(r)==20 and
            all(x is None or (type(x) is int and x in (0,1)) for x in r) for r in rows),'hypotheses')
    allowed=tuple(i for i in range(12) if all(r[i] is not None for r in rows))
    def split(state,i):
        return tuple(tuple(r for r in state if r[i]==y) for y in (0,1))
    def leaf(state):
        answer=consensus(state)
        return dict(answer=answer,n=len(state),cost=4*len(state)*answer.count(None),calls=0)
    def branch(state,i,children):
        return dict(index=i,children=children,n=len(state),
                    cost=len(state)+sum(t['cost'] for t in children if t),
                    calls=len(state)+sum(t['calls'] for t in children if t))
    def rank(t):
        return t['cost'],t['calls']
    def fixed(state,seq):
        if not seq:return leaf(state)
        return branch(state,seq[0],tuple(fixed(part,seq[1:]) if part else None
                                         for part in split(state,seq[0])))
    if policy=='none':return leaf(rows)
    if policy=='first':return fixed(rows,allowed[:budget])
    if policy=='random':
        order=Random(int(fingerprint(rows),16)).sample(allowed,min(budget,len(allowed)))
        return fixed(rows,order)
    if policy=='pair':
        return min((fixed(rows,seq) for size in range(budget+1)
                    for seq in combinations(allowed,size)),key=rank)
    @lru_cache(None)
    def search(state,left):
        best=leaf(state)
        if not left:return best
        for i in allowed:
            parts=split(state,i)
            if not all(parts):continue
            depth=left-1 if policy=='active' else 0
            trial=branch(state,i,tuple(search(part,depth) for part in parts))
            if rank(trial)<rank(best):best=trial
        if policy=='greedy' and 'index' in best and left>1:
            i=best['index']
            return branch(state,i,tuple(search(part,left-1) for part in split(state,i)))
        return best
    return search(rows,budget)


def execute(rows,tree,ask,budget=2):
    """ask(index) is the only feedback channel. No arbitrary target reads."""
    require(type(budget) is int and 0<=budget<=2,'grant')
    state=rows
    trace=[]
    while 'index' in tree:
        i=tree['index']
        require(type(i) is int and 0<=i<12 and len(trace)<budget and
                all(q!=i for q,_ in trace) and all(r[i] is not None for r in state),'probe grant')
        y=ask(i)
        require(type(y) is int and y in (0,1),'feedback')
        trace.append((i,y))
        state=tuple(r for r in state if r[i]==y)
        if not state:return dict(trace=trace,answer=(None,)*8,remaining=0,status='contradiction')
        tree=tree['children'][y]
    answer=consensus(state)
    require(tuple(tree['answer'])==answer,'leaf mismatch')
    return dict(trace=trace,answer=answer,remaining=len(state),
                status='partial' if None in answer else 'resolved')
