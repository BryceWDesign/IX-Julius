"""Typed, finite symbolic hypothesis synthesis for GENESIS research.

Programs are inert tuples interpreted by a fixed evaluator. No eval, exec, code
generation, subprocesses, network operations, or modification of this evaluator.
"""
from functools import lru_cache
from fractions import Fraction
from itertools import product
from collections import Counter
from .core import canonical, require
from .concepts import Model, signature


def freeze(x):
    return tuple(map(freeze, x)) if isinstance(x, (list, tuple)) else x


def complexity(p):
    if not isinstance(p, tuple):
        return 1
    return 1 + sum(complexity(q) for q in p[1:]) if p else 1


def numeric(p, x):
    op = p[0]
    if op == 'poly':
        # Newton-form exact polynomial, data-only rational coefficients.
        knots, coefficients=p[1:]
        total=Fraction(*coefficients[-1])
        for i in range(len(coefficients)-2,-1,-1):
            total=Fraction(*coefficients[i])+(x[0]-knots[i])*total
        return total.numerator if total.denominator==1 else None
    if op == 'v':
        return x[p[1]]
    if op == 'k':
        return p[1]
    a = numeric(p[1], x)
    if op == 'neg':
        return -a
    if op == 'abs':
        return abs(a)
    b = numeric(p[2], x)
    if op == 'add':
        return a+b
    if op == 'sub':
        return a-b
    if op == 'mul':
        return a*b
    if op == 'min':
        return min(a,b)
    if op == 'max':
        return max(a,b)
    raise ValueError('unregistered arithmetic operation')


def binary(a, b):
    for op in ('add','sub','mul','min','max'):
        if op in ('add','mul','min','max') and a>b:
            continue
        # Remove trivial structural duplications without using observations.
        if a==b and op in ('min','max','sub'):
            continue
        yield op,a,b


@lru_cache(maxsize=3)
def num_bank(arity):
    require(type(arity) is int and 1<=arity<=3,'arity')
    variables = [('v',i) for i in range(arity)]
    constants = [('k',i) for i in range(-3,4)]
    atoms = variables+constants
    first = {('neg',a) for a in variables} | {('abs',a) for a in variables}
    for a,b in product(atoms,repeat=2):
        if a in variables or b in variables:
            first.update(binary(a,b))
    second = set()
    for a in sorted(first):
        second.update((op,a) for op in ('neg','abs'))
        for b in atoms:
            second.update(binary(a,b))
            second.update(binary(b,a))
    return tuple(sorted(set(atoms)|first|second,key=lambda p:(complexity(p),p)))


def grid(p, x):
    g=tuple(tuple(r) for r in x)
    for op in p:
        k=op[0]
        if k=='transpose':
            g=tuple(zip(*g))
        elif k=='rot':
            for _ in range(op[1]):
                g=tuple(zip(*g[::-1]))
        elif k=='flip':
            g=g[::-1] if op[1]==0 else tuple(r[::-1] for r in g)
        elif k=='swap':
            a,b=op[1:]
            g=tuple(tuple(b if c==a else a if c==b else c for c in r) for r in g)
        elif k=='replace':
            a,b=op[1:]
            g=tuple(tuple(b if c==a else c for c in r) for r in g)
        else:
            raise ValueError('unregistered grid operation')
    return g


@lru_cache(maxsize=32)
def grid_bank(colors):
    geometry=(('transpose',),('rot',1),('rot',2),('rot',3),('flip',0),('flip',1))
    changes=tuple(('swap',a,b) for a in colors for b in colors if a<b)+tuple(
        ('replace',a,b) for a in colors for b in colors if a!=b)
    ops=geometry+changes
    # Every pair of geometry/color operations, and two color substitutions.
    return tuple(sorted({()}|{(a,) for a in ops}|{(a,b) for a in ops for b in ops},
                        key=lambda p:(len(p),p)))


def evaluate(kind, program, x):
    p=freeze(program)
    if kind=='numeric':
        return numeric(p,x)
    if kind=='grid':
        return grid(p,x)
    if kind=='concept':
        axes,cells=p
        key=signature(axes,x)
        return dict(cells).get(key)
    raise ValueError('unsupported hypothesis kind')


@lru_cache(maxsize=384)
def fit_programs(kind, schema, rows):
    """Incremental version space, retaining *every* matching program in the grammar."""
    if not rows:
        return num_bank(schema[0]) if kind=='numeric' else grid_bank(schema)
    previous=fit_programs(kind,schema,rows[:-1])
    x,y=rows[-1]
    return tuple(p for p in previous if evaluate(kind,p,x)==y)


def polynomial(rows):
    """Alternative representation: exact divided differences, at most degree four.

    Require at least six points and exact agreement with ALL observations, not
    a high-degree interpolant selected by audit or holdout data.
    """
    if len(rows)<6:
        return None
    ordered=sorted((x[0],y) for x,y in rows)
    knots=tuple(x for x,_ in ordered[:5])
    values=[Fraction(y) for _,y in ordered[:5]]
    coefficients=[values[0]]
    for width in range(1,5):
        values=[(values[i+1]-values[i])/(knots[i+width]-knots[i])
                for i in range(len(values)-1)]
        coefficients.append(values[0])
    while len(coefficients)>1 and not coefficients[-1]:
        coefficients.pop()
    candidate=('poly',knots[:len(coefficients)-1],
               tuple((c.numerator,c.denominator) for c in coefficients))
    return candidate if all(numeric(candidate,x)==y for x,y in rows) else None


def fit(record):
    kind=record['kind']
    if kind=='concept':
        model=Model(record['rows'])
        return tuple(sorted((rule.axes,tuple(sorted((k,v[0]) for k,v in rule.cells.items())))
                            for rule in model.rules))
    rows=tuple((freeze(x),freeze(y)) for x,y in record['rows'])
    programs=fit_programs(kind,tuple(record['schema']),rows)
    if not programs and kind=='numeric' and record['schema']==[1]:
        candidate=polynomial(rows)
        if candidate is not None:
            return (candidate,)
    if not programs and record.get('capabilities'):
        from .expansion_programs import asc_fit
        return asc_fit(kind,record['schema'],record['rows'],record['capabilities'])
    return programs


def output(record, models, x):
    if not models:
        return {'answer':None,'confidence':0.,'disagreement':1.,'alternatives':0}
    votes=Counter(evaluate(record['kind'],p,x) for p in models)
    n=len(models)
    unknown=votes.pop(None,0)
    if not votes:
        return {'answer':None,'confidence':0.,'disagreement':1.,'alternatives':0}
    y,count=min(votes.items(),key=lambda kv:(-kv[1],canonical(kv[0])))
    # Agreement among programs is not a probability of truth. Abstain unless unanimous.
    return {'answer':y if count==n else None,'confidence':count/n,
            'disagreement':1-sum((v/n)**2 for v in votes.values()),
            'alternatives':len(votes),'unknown':unknown}


def strategy(record,models):
    if not models:
        return 'unresolved'
    if record['kind']=='numeric':
        if models[0][0]=='poly':return 'polynomial'
        if record.get('capabilities') and models[0] not in num_bank(record['schema'][0]):
            return 'expanded-arithmetic'
        return 'arithmetic'
    if record['kind']=='grid' and record.get('capabilities') and len(models[0])>2:
        return 'expanded-grid-program'
    return 'grid-program' if record['kind']=='grid' else 'concept-rule'


def select_candidate(record, models):
    if not models:
        return None
    if record['kind']=='grid':
        return min(models,key=lambda p:(len(p),p))
    if record['kind']=='concept':
        return min(models,key=lambda p:(len(p[0]),p))
    return min(models,key=lambda p:(complexity(p),p))


def distance(kind,a,b):
    if kind=='numeric':
        return min(1.,sum(abs(x-y) for x,y in zip(a,b))/(8*len(a)))
    if kind=='concept':
        return sum(a[k]!=b[k] for k in a)/len(a)
    if len(a)!=len(b) or len(a[0])!=len(b[0]):
        return 1.
    return sum(x!=y for ra,rb in zip(a,b) for x,y in zip(ra,rb))/(len(a)*len(a[0]))
