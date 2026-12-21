"""Finite four-round source model. Plan before observing any replies."""
from functools import lru_cache
from itertools import product
from .core import require

ROUNDS=4
POLICIES=('active','fixed','repeat','sweep','static')
PATTERNS=tuple(tuple(start ^ int(t>=cut) for t in range(4))
               for start in (0,1) for cut in (4,1,2,3))


def library(rows,static=False):
    require(type(rows) is tuple and 1<=len(rows)<=16 and
            all(type(r) is tuple and len(r)==20 and
                all(x is None or type(x) is int and x in (0,1) for x in r) for r in rows),'models')
    return [(r,p) for r in rows for p in PATTERNS if not static or p[0]==p[-1]]


def build(rows,static=False):
    models=library(rows,static)
    queries=tuple(i for i in range(6) if all(r[i] is not None for r in rows))
    full=(1<<len(models))-1
    masks={(t,i):sum(1<<j for j,(r,p) in enumerate(models) if r[i]^p[t])
           for t in range(ROUNDS) for i in queries}
    columns=list(zip(*(r[12:]+(int(p[0]!=p[-1]),) for r,p in models)))
    evidence=[tuple(sum(1<<j for j,b in enumerate(col) if b==y) for y in (0,1)) for col in columns]

    @lru_cache(None)
    def terminal(state):
        if not state:return 0
        return state.bit_count()*sum((4 if j==8 else 1) for j,(a,b) in enumerate(evidence)
                                     if state & ~a and state & ~b)

    def split(state,t,i):
        ones=state & masks[t,i]
        return state^ones,ones

    @lru_cache(None)
    def best(state,t):
        if not state or t==ROUNDS or not queries:return terminal(state),None
        return min((sum(best(part,t+1)[0] for part in split(state,t,i)),i) for i in queries)

    def fixed_cost(seq):
        parts=[full]
        for t,i in enumerate(seq):
            parts=[q for p in parts for q in split(p,t,i) if q]
        return sum(map(terminal,parts))

    def emit(state,t,schedule=None):
        if not state or t==ROUNDS or not queries:return None
        i=best(state,t)[1] if schedule is None else schedule[t]
        return [i,*[emit(part,t+1,schedule) for part in split(state,t,i)]]

    if static:return {'static':emit(full,0)}
    fixed=min(product(queries,repeat=4),key=fixed_cost) if queries else ()
    repeat=queries[:1]*4
    sweep=(queries*4)[:4]
    return dict(active=emit(full,0),fixed=emit(full,0,fixed),
                repeat=emit(full,0,repeat),sweep=emit(full,0,sweep))


def plans(rows):
    return {**build(rows),**build(rows,True)}


def run(rows,policy,tree,ask):
    require(policy in POLICIES,'policy')
    state=library(rows,policy=='static')
    trace=[]
    first_alarm=None
    for t in range(ROUNDS):
        if tree is None:
            require(not state or not any(all(r[i] is not None for r in rows) for i in range(6)),'early stop')
            break
        i=tree[0]
        require(type(i) is int and 0<=i<6 and all(r[i] is not None for r in rows),'ineligible query')
        y=ask(i)
        require(type(y) is int and y in (0,1),'reply')
        trace.append([i,y])
        state=[(r,p) for r,p in state if r[i]^p[t]==y]
        if state and first_alarm is None and all(p[0]!=p[t] for r,p in state):
            first_alarm=t+1
        if not state:break
        tree=tree[1+y]
    def agree(vals):
        s=set(vals)
        return next(iter(s)) if len(s)==1 else None
    return dict(trace=trace,remaining=len(state),alarm=first_alarm if state else None,
                changed=agree(int(p[0]!=p[-1]) for r,p in state),
                final_inverted=agree(p[-1] for r,p in state),
                answer=[agree(r[j] for r,p in state) for j in range(12,20)])
