"""Optional compatibility check using current training only, before native fitting."""
from itertools import combinations
from .adapt import encode
from .core import require


def inconsistency(train,path):
    rows=[(encode(x,path),y) for x,y in train]
    require(0<len(rows)<=64 and len(set(x for x,y in rows))==len(rows)
            and all(type(y) is int and y in (0,1) for x,y in rows),'training')
    def cost(a,b):
        groups=[[0,0] for _ in range(4)]
        for x,y in rows:groups[x[a]*2+x[b]][y]+=1
        return sum(map(min,groups))
    return min(cost(a,b) for a,b in combinations(range(6),2))


def screen(train,path):
    raw=inconsistency(train,())
    changed=inconsistency(train,path)
    return dict(raw=raw,changed=changed,choice='recent' if changed<raw else 'raw')
