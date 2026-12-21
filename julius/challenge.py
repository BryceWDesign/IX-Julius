"""A target-aware counterexample search over six binary inputs. No evaluator imports."""
from itertools import combinations,product
from functools import lru_cache
from .core import require

DOMAIN=tuple(product(range(2),repeat=6))
INDEX={x:i for i,x in enumerate(DOMAIN)}

def mask(rows):
    return sum(1<<INDEX[x] for x in set(rows))

def points(bits):
    return [x for i,x in enumerate(DOMAIN) if bits>>i&1]

def distance(a,b):
    return sum(x!=y for x,y in zip(a,b,strict=True))

@lru_cache(maxsize=1)
def alternatives():
    """Unique finite change regions. A mask toggles the incumbent inside its region."""
    regions={}
    for width in range(1,6):
        for group in combinations(range(6),width):
            for values in product(range(2),repeat=width):
                cells=mask(x for x in DOMAIN if tuple(x[j] for j in group)==values)
                regions.setdefault(cells,('projection',group,values))
    for center in DOMAIN:
        for radius in (1,2):
            cells=mask(x for x in DOMAIN if distance(x,center)<=radius)
            regions.setdefault(cells,('ball',center,radius))
    return tuple(regions.items())

def valid(x):
    return type(x) in (list,tuple) and len(x)==6 and all(type(v) is int and v in (0,1) for v in x)

def challenge(known,pool,targets,forecast):
    """forecast is a mapping from all 64 points to the incumbent's bit."""
    require(known and pool and targets,'empty partition')
    require(all(valid(x) and type(y) is int and y in (0,1) for x,y in known),'bad observation')
    seen=[tuple(x) for x,y in known]
    require(all(valid(x) for x in (*pool,*targets)),'input')
    pool=list(map(tuple,pool))
    targets=list(map(tuple,targets))
    rows=seen+pool+targets
    require(len(rows)==len(set(rows)) and set(rows)==set(DOMAIN),'incomplete or reused input')
    require(set(forecast)==set(DOMAIN) and all(valid(x) and type(y) is int and y in (0,1)
            for x,y in forecast.items()),'incumbent')
    require(all(forecast[tuple(x)]==y for x,y in known),'contradicted incumbent')
    observed=mask(seen)
    query=mask(targets)
    available=mask(pool)
    fits=[(m,w) for m,w in alternatives() if not m&observed]
    relevant=[(m,w) for m,w in fits if m&query]
    testable=[(m,w) for m,w in relevant if m&available]
    scores=[]
    for x in pool:
        matches=[(m,w) for m,w in testable if m>>INDEX[x]&1]
        scores.append(dict(x=x,impact=sum((m&query).bit_count() for m,w in matches),
                           relevant=len(matches),all_unseen=sum((m>>INDEX[x])&1 for m,w in fits)))
    best=max(scores,key=lambda r:(r['impact'],r['relevant']))
    x=best['x']
    witnesses=[]
    for m,why in testable:
        if m>>INDEX[x]&1:
            witnesses.append(dict(rule=why,mask=m,probe_value=1-forecast[x],
                                  target_flips=[(t,1-forecast[t]) for t in points(m&query)]))
    return dict(choice=x if witnesses else None,expected=forecast[x] if witnesses else None,
                scores=scores,witnesses=witnesses,inventory=len(alternatives()),consistent=len(fits),
                relevant=len(relevant),untestable=len(relevant)-len(testable),
                status='challenge' if witnesses else 'no_distinguishing_probe_in_grammar')
