"""No family identifiers, target answers or seed values enter selection."""
from itertools import combinations,zip_longest

def features(domain,x):
    if domain=='bits':return tuple(x)
    if domain=='numbers':return len(x),int(x[0]<0),int(x[-1]<0),int(len(set(x))<len(x))
    return len(x),len(x[0]),int(x[0][0]!=0),int(x[-1][-1]!=0)

def projections(domain,x):
    feats=features(domain,x)
    return [{tuple((j,feats[j]) for j in group) for group in combinations(range(len(feats)),n)}
             for n in (1,2,3)]

def gaps(domain,x,known):
    seen=[projections(domain,y) for y in known]
    return tuple(len(g.difference(*(v[i] for v in seen))) for i,g in enumerate(projections(domain,x)))

def choose(domain,train,q,audit,pool,method):
    known=train+[q[i] for i in audit]
    selected=[]
    for _ in range(2):
        def rank(j):
            if method=='random':return 0
            if method=='distance':
                return min(sum(a!=b for a,b in zip_longest(q[j],x)) for x in known)
            if method!='projection':raise ValueError(method)
            return gaps(domain,q[j],known)
        i=max((j for j in pool if j not in selected),key=rank)
        selected.append(i)
        known.append(q[i])
    return selected

