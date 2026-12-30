"""Finite relational structures and compositional predicate induction."""
from itertools import product
from functools import lru_cache

@lru_cache(maxsize=256)
def adjacency(facts):
    graph={}
    for r,a,b in facts:
        graph.setdefault((r,False,a),set()).add(b);graph.setdefault((r,True,b),set()).add(a)
    return graph

def path(p,x):
    graph=adjacency(tuple(tuple(f) for f in x['facts']))
    a,b=x['query'];nodes={a}
    for r,inv in p:
        nodes={v for u in nodes for v in graph.get((r,inv,u),())}
        if not nodes:return False
    return b in nodes

def evaluate(p,x,depth=0):
    if depth>6 or not p:raise ValueError('relational expression')
    k=p[0]
    if k=='path' and len(p)==2 and 1<=len(p[1])<=3:return path(p[1],x)
    if k=='same' and len(p)==1:return x['query'][0]==x['query'][1]
    if k=='not' and len(p)==2:return not evaluate(p[1],x,depth+1)
    if k in ('and','or') and len(p)==3:
        a=evaluate(p[1],x,depth+1);b=evaluate(p[2],x,depth+1)
        return a and b if k=='and' else a or b
    raise ValueError('relational operator')

def search(rows,targets,library,budget):
    xs=[x for x,y in rows]+list(targets);n=len(rows);ys=tuple(y for x,y in rows)
    vocab=sorted({r for x,y in rows for r,a,b in x['facts']})
    atoms=tuple(product(vocab,(False,True)));vectors={};fits=[];best=None;attempts=0;truncated=False
    def add(p,c,v=None):
        nonlocal attempts,best,truncated
        if attempts>=budget:truncated=True;return
        attempts+=1
        if v is None:v=tuple(evaluate(p,x) for x in xs)
        if v[:n]==ys:
            if best is None or c<best:best=c;fits.clear()
            if c==best:fits.append(p)
        if v in vectors and vectors[v][0]<=c:return
        vectors[v]=(c,p)
    add(('same',),1)
    for length in range(1,4):
        if best is not None and length>best:break
        for p in product(atoms,repeat=length):
            add(('path',p),length)
            if truncated:break
        if truncated:break
    # Finite-world negation and Boolean composition are learned, not assumptions
    # about absent real-world evidence.
    vs=list(vectors.items())
    if not truncated:
        for v,(c,p) in vs:
            if best is None or c+1<=best:add(('not',p),c+1,tuple(not a for a in v))
            if truncated:break
    if not truncated and (best is None or best>=3):
        small=sorted(vectors.items(),key=lambda q:(q[1][0],repr(q[1][1])))[:100]
        for v,(c,p) in small:
            for w,(d,q) in small:
                if repr(p)>repr(q) or (best is not None and c+d+1>best):continue
                add(('and',p,q),c+d+1,tuple(a and b for a,b in zip(v,w)))
                add(('or',p,q),c+d+1,tuple(a or b for a,b in zip(v,w)))
                if truncated:break
            if truncated:break
    return fits,dict(attempts=attempts,budget=budget,minimum_cost=best,distinct_vectors=len(vectors),
                     predicate_vocabulary=vocab,search_truncated=truncated,scope='closed supplied finite graph, not open-world factual negation')
