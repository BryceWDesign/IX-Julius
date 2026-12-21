"""Fixed decisions for two audited readers with eight extra calibration labels."""
from .core import require


def arbitrate(z,v,labels):
    require(len(z)==len(v)==24 and len(labels)==8,'batch')
    require(all(type(y) is int and y in (0,1) for y in labels),'label')
    require(all(y is None or (type(y) is int and y in (0,1)) for p in (z,v) for y in p),'answer')
    def trust(p):
        evidence=[a==b for a,b in zip(p[:8],labels) if a is not None]
        return len(evidence)>=2 and all(evidence)
    good=(trust(z),trust(v))
    results=[]
    for a,b in zip(z[8:],v[8:]):
        conflict=a is not None and b is not None and a!=b
        old=None if conflict else b if a is None else a
        x,y=(a if good[0] else None),(b if good[1] else None)
        choice=y if x is None else x if y is None or x==y else None
        results.append(dict(combined=old,resolve=choice if conflict else old,
                            screened=choice,zero=a,vincent=b,zero_checked=x,vincent_checked=y,
                            zero_first=a if a is not None else b,vincent_first=b if b is not None else a))
    return {key:[r[key] for r in results] for key in results[0]}
