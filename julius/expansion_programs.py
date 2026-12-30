"""Bounded data-only reasoning abstractions over Julius's native symbolic operators."""
from itertools import product
from functools import lru_cache
from .core import require, fingerprint
from .asc_models import freeze, num_bank, grid_bank, evaluate, polynomial

MAX_NODES=28
MAX_DEPTH=8
MAX_GRID_OPS=8
MAX_LIBRARY=16
MAX_CANDIDATES=30000
DEFAULT_BUDGET=14000
UNARY=('neg','abs')
BINARY=('add','sub','mul','min','max')
COMMUTATIVE={'add','mul','min','max'}


def size(p):
    return 1+sum(size(a) for a in p[1:] if isinstance(a,tuple))


def depth(p):
    return 1+max((depth(a) for a in p[1:] if isinstance(a,tuple)),default=0)


def validate(kind,p,arity=None):
    p=freeze(p)
    if kind=='numeric':
        require(type(arity) is int and 1<=arity<=3,'numeric arity')
        count=0
        def walk(q,d):
            nonlocal count
            count+=1
            require(count<=MAX_NODES and d<=MAX_DEPTH and type(q) is tuple and q and
                    type(q[0]) is str,'numeric program bound or shape')
            op=q[0]
            if op=='v':
                require(len(q)==2 and type(q[1]) is int and 0<=q[1]<arity,'variable index')
            elif op=='k':
                require(len(q)==2 and type(q[1]) is int and -3<=q[1]<=3,'constant bound')
            elif op in UNARY:
                require(len(q)==2,'unary arity');walk(q[1],d+1)
            elif op in BINARY:
                require(len(q)==3,'binary arity');walk(q[1],d+1);walk(q[2],d+1)
            else:
                raise ValueError('unknown numeric operation')
        walk(p,1)
    elif kind=='grid':
        require(type(p) is tuple and 0<len(p)<=MAX_GRID_OPS,'grid program bound')
        for op in p:
            require(type(op) is tuple and op and type(op[0]) is str,'grid operation shape')
            name=op[0]
            if name=='transpose':require(len(op)==1,'transpose arity')
            elif name=='rot':require(len(op)==2 and type(op[1]) is int and op[1] in (1,2,3),'rotation')
            elif name=='flip':require(len(op)==2 and type(op[1]) is int and op[1] in (0,1),'reflection')
            elif name in ('swap','replace'):
                require(len(op)==3 and all(type(x) is int and 0<=x<=9 for x in op[1:]) and op[1]!=op[2],'color operation')
            else:raise ValueError('unknown grid operation')
    else:raise ValueError('unsupported program kind')
    return p


def variables(p):
    if p[0]=='v':return {p[1]}
    return set().union(*(variables(a) for a in p[1:] if isinstance(a,tuple)))


def substitute(p,args):
    if p[0]=='v':return args[p[1]]
    return tuple(substitute(a,args) if isinstance(a,tuple) else a for a in p)


def binary(op,a,b):
    if op in COMMUTATIVE and a>b:a,b=b,a
    return op,a,b


def useful(kind,p):
    if kind=='grid':return len(p)>=2
    return bool(variables(p)) and sum(1 for _ in operators(p))>=2


def operators(p):
    if p[0] in UNARY+BINARY:
        yield p[0]
        for a in p[1:]:yield from operators(a)


def signature(kind,p,arity):
    """Finite structural/behavioral deduplication; not proof of semantic equivalence."""
    if kind=='numeric':
        inputs=list(product((-5,-2,0,1,4),repeat=arity))
    else:
        inputs=[((0,1,2),(3,4,5)),((9,8),(7,6),(5,4)),
                ((1,2,3),(3,2,1),(0,9,8)),((0,),(2,),(7,))]
    return fingerprint([evaluate(kind,p,x) for x in inputs])


def capability(kind,arity,program):
    p=validate(kind,program,arity)
    if kind=='numeric':
        used=sorted(variables(p))
        require(used and useful(kind,p),'trivial numeric abstraction')
        remap={v:('v',i) for i,v in enumerate(used)}
        p=substitute(p,remap)
        arity=len(used)
    else:
        require(useful(kind,p),'trivial grid abstraction')
        arity=0
    body={'kind':kind,'arity':arity,'program':p}
    return dict(body,id=fingerprint(body),signature=signature(kind,p,arity))


def validate_library(library):
    require(type(library) in (list,tuple) and len(library)<=MAX_LIBRARY,'library size')
    seen=set();semantics=set();result=[]
    for e in library:
        require(type(e) is dict and set(e)=={'id','signature','kind','arity','program'},'capability fields')
        c=capability(e['kind'],e['arity'],e['program'])
        require(c['id']==e['id'] and c['signature']==e['signature'],'capability identity')
        key=(c['kind'],c['arity'],c['signature'])
        require(c['id'] not in seen and key not in semantics,'duplicate capability')
        seen.add(c['id']);semantics.add(key);result.append(c)
    return result


def numeric_atoms(arity):
    return tuple(('v',i) for i in range(arity))+tuple(('k',i) for i in range(-3,4))


def grid_atoms(colors):
    return tuple(p[0] for p in grid_bank(tuple(colors)) if len(p)==1)


def bindings(arity,n):
    atoms=numeric_atoms(arity)
    # Variable-only bindings first; then all finite atom bindings, independent of labels.
    return sorted(product(atoms,repeat=n),key=lambda xs:(sum(x[0]=='k' for x in xs),xs))


def numeric_learned(arity,library):
    atoms=numeric_atoms(arity)
    macros=[e for e in library if e['kind']=='numeric']
    if not macros:return
    instances=[];seen=set()
    for e in reversed(macros):
        for args in bindings(arity,e['arity']):
            q=substitute(e['program'],args)
            if not variables(q) or q in seen:continue
            seen.add(q);instances.append(q)
    # Start with already learned operator applications, then new compositions.
    yield from instances
    for q in instances:
        for op in UNARY:yield op,q
        for a in atoms:
            for op in BINARY:
                yield binary(op,q,a)
                if op=='sub':yield op,a,q
        # Self-composition with a shared argument and pairwise combinations
        # are new data programs rather than new executable operators.
        for op in BINARY:yield binary(op,q,q)
    for q in instances:
        for r in instances:
            for op in BINARY:
                yield binary(op,q,r)
    # A known abstraction can take another abstraction as an argument.
    for e in reversed(macros):
        for q in instances:
            for pos in range(e['arity']):
                for args in bindings(arity,e['arity']-1):
                    yield substitute(e['program'],args[:pos]+(q,)+args[pos:])


def grid_learned(colors,library):
    # Prior programs with literal colors outside the observed palette are allowed
    # only if those colors occur in an approved previously learned operator.
    macros=[e['program'] for e in reversed(library) if e['kind']=='grid']
    ops=grid_atoms(colors)
    yield from macros
    for p in macros:
        for op in ops:
            yield p+(op,)
            yield (op,)+p
    for p in macros:
        for q in macros:yield p+q
    for p in macros:
        for a,b in product(ops,repeat=2):
            yield p+(a,b);yield (a,)+p+(b,);yield (a,b)+p


def generic(kind,schema):
    """Unguided grammar growth control, same candidate and row-evaluation budget."""
    if kind=='numeric':
        atoms=numeric_atoms(schema[0])
        base=num_bank(schema[0])
        # Enumerate all third-operation extensions in fixed structural order.
        for p in base:
            for op in UNARY:yield op,p
            for a in atoms:
                for op in BINARY:
                    yield binary(op,p,a)
                    if op=='sub':yield op,a,p
            for op in BINARY:yield binary(op,p,p)
        for p in base:
            for q in base:
                for op in BINARY:yield binary(op,p,q)
    else:
        ops=grid_atoms(schema)
        for p in grid_bank(tuple(schema)):
            for op in ops:yield p+(op,);yield (op,)+p
        for p in grid_bank(tuple(schema)):
            for a,b in product(ops,repeat=2):yield p+(a,b)


def learned(kind,schema,library):
    return numeric_learned(schema[0],library) if kind=='numeric' else grid_learned(schema,library)


def admissible(kind,p,schema):
    if kind=='numeric':
        return size(p)<=MAX_NODES and depth(p)<=MAX_DEPTH
    return 0<len(p)<=MAX_GRID_OPS


def apply(kind,p,x):
    y=evaluate(kind,p,x)
    if kind=='numeric' and (type(y) is not int or abs(y)>10**9):return None
    return y


def _solve_uncached(kind,schema,rows,library=(),mode='adaptive',budget=DEFAULT_BUDGET):
    """Base grammar first; bounded extra search only when base is exhausted.

    Counts tested distinct programs and actual fit-row evaluations. No target
    labels used. All matching programs kept within the search budget.
    """
    require(kind in ('numeric','grid') and mode in ('native','generic','adaptive'),'search policy')
    require(type(budget) is int and 1<=budget<=MAX_CANDIDATES,'candidate budget')
    rows=tuple((freeze(x),freeze(y)) for x,y in rows)
    lib=validate_library(library) if mode=='adaptive' else []
    base=num_bank(schema[0]) if kind=='numeric' else grid_bank(tuple(schema))
    tested=seen_count=fit_rows=0
    seen=set();matches=[];stage='native'; exhausted=True
    # Cap proposal generator visits too: duplicate/oversized programs cannot loop unbounded.
    visit_limit=budget*12
    def scan(programs):
        nonlocal tested,seen_count,fit_rows
        for p in programs:
            seen_count+=1
            if seen_count>visit_limit or tested>=budget:return False
            if p in seen:continue
            seen.add(p)
            if not admissible(kind,p,schema) and p!=():continue
            tested+=1
            good=True
            for x,y in rows:
                fit_rows+=1
                if apply(kind,p,x)!=y:good=False;break
            if good:matches.append(p)
        return True
    exhausted=scan(base)
    if exhausted and not matches and kind=='numeric' and schema==[1] and len(rows)>=6:
        # Native polynomial fallback is not a promotable macro.
        p=polynomial(rows)
        if p is not None:
            matches.append(p);stage='polynomial'
    if exhausted and not matches and mode!='native':
        stage=mode
        exhausted=scan(learned(kind,schema,lib) if mode=='adaptive' else generic(kind,schema))
    return {'models':matches,'tested':tested,'fit_rows':fit_rows,'visited':seen_count,
            'stage':stage,'exhausted':exhausted,'budget':budget}


def solve(kind,schema,rows,library=(),mode='adaptive',budget=DEFAULT_BUDGET):
    from .unified_compute import CURRENT
    memo=CURRENT.get()
    if memo is None:
        return _solve_uncached(kind,schema,rows,library,mode,budget)
    return memo.search(_solve_uncached,kind,schema,rows,library,mode,budget)


def candidate(kind,models):
    if not models:return None
    return min(models,key=lambda p:(len(p) if kind=='grid' else size(p),p))


def predict(kind,models,x):
    if not models:return None
    first=apply(kind,models[0],x)
    return first if first is not None and all(apply(kind,p,x)==first for p in models[1:]) else None


@lru_cache(maxsize=96)
def _asc_fit_cached(kind,schema,rows,lib_blob):
    import json
    lib=validate_library(json.loads(lib_blob))
    tested=visits=0;seen=set();models=[]
    for p in learned(kind,schema,lib):
        visits+=1
        if visits>120000 or tested>=12000:break
        if p in seen or not admissible(kind,p,schema):continue
        seen.add(p);tested+=1
        if all(apply(kind,p,x)==y for x,y in rows):models.append(p)
    return tuple(models)


def asc_fit(kind,schema,rows,library):
    """Optional ASC fallback, called only after its original grammar fails."""
    from .core import canonical
    return _asc_fit_cached(kind,tuple(schema),tuple((freeze(x),freeze(y)) for x,y in rows),
                           canonical(library))
