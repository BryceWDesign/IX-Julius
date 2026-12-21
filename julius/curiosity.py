"""Question selection using finite, deduplicated Boolean explanations."""
from functools import lru_cache
from fractions import Fraction
from itertools import combinations,product
from .core import require,normalize
from .policy import gaps

DOMAIN=tuple(product((0,1),repeat=6))
METHODS=('none','random','novelty','split','intrinsic','directed')


@lru_cache(1)
def library():
    # Every function of fewer than three inputs also has a three-input table.
    rules=set()
    for i,j,k in combinations(range(6),3):
        cells=[0]*8
        for b,x in enumerate(DOMAIN):
            cells[x[i]*4+x[j]*2+x[k]]|=1<<b
        for table in range(256):
            rules.add(sum(m for n,m in enumerate(cells) if table>>n&1))
    rules=sorted(rules)
    return (1<<len(rules))-1,{x:sum(1<<j for j,f in enumerate(rules) if f>>i&1)
                              for i,x in enumerate(DOMAIN)}


def gain(state,query,goals):
    """Expected new unanimous points and variance decrease under uniform model mass."""
    _,columns=library()
    n=state.bit_count()
    yes=state&columns[query]
    a=yes.bit_count()
    b=n-a
    require(a*b>0,'uninformative question')
    resolved=squared=0
    for t in goals:
        if t==query:continue
        col=state&columns[t]
        c=col.bit_count()
        if c in (0,n):continue
        both=(yes&col).bit_count()
        resolved+=a*int(both in (0,a))+b*int(c-both in (0,b))
        squared+=(n*both-a*c)**2
    return Fraction(resolved,n),Fraction(squared,n*n*a*b),min(a,b)


def select(rows,targets=(),forbidden=(),method='intrinsic',rng=None,tolerate=0):
    require(method in METHODS and len(rows)<=64 and len(targets)<=64 and len(forbidden)<=64,'bounds')
    require(type(tolerate) is int and tolerate in (0,1),'tolerance')
    seen={}
    one_error=0
    state,columns=library()
    for x,y in rows:
        x=normalize('bits',x)
        require(x not in seen and type(y) is int and y in (0,1),'evidence')
        seen[x]=y
        match=columns[x] if y else ~columns[x]
        one_error=(one_error&match)|(state&~match)
        state&=match
    if tolerate:state|=one_error
    target=[normalize('bits',x) for x in targets]
    excluded=[normalize('bits',x) for x in forbidden]
    blocked=set(seen)|set(target)|set(excluded)
    require(len(blocked)==len(rows)+len(target)+len(excluded),'overlap')
    pool=[x for x in DOMAIN if x not in blocked]
    n=state.bit_count()
    ones=lambda x:(state&columns[x]).bit_count()
    predictions=[None if not n or 0<ones(x)<n else int(ones(x)==n) for x in target]
    out=dict(models=n,answers=predictions,available=len(pool),question=None)
    if not n:return dict(out,reason='inconsistent')
    if method=='none':return dict(out,reason='disabled')
    if n==1:return dict(out,reason='identified')
    if method=='directed' and target and None not in predictions:return dict(out,reason='resolved')
    choices=[x for x in pool if 0<ones(x)<n]
    if not choices:return dict(out,reason='no_distinguishing_input')
    if method=='random':
        require(rng is not None,'random source')
        x=rng.choice(pool)
    elif method=='novelty':
        @lru_cache(None)
        def novelty(p):return gaps('bits',p,list(seen))
        x=max(pool,key=novelty)
        if not any(novelty(x)):return dict(out,reason='no_gap')
    elif method=='split':
        x=max(choices,key=lambda p:min(ones(p),n-ones(p)))
    else:
        goals=target if method=='directed' and target else pool
        rank,x=max(((gain(state,p,goals),p) for p in choices),
                   key=lambda t:(t[0],tuple(-v for v in t[1])))
        if method=='directed' and target and not rank[1]:
            return dict(out,reason='no_one_step_gain')
        out['expected_resolved']=str(rank[0])
        out['variance_drop']=str(rank[1])
    out.update(reason='ask',question=x,votes=[n-ones(x),ones(x)],
               prompt='What output does the system produce for '+''.join(map(str,x))+'?')
    return out
