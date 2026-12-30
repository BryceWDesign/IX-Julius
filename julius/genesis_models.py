"""Finite, data-only hypothesis representations. No generated executable code."""
from functools import lru_cache
from itertools import product
from math import fsum
from .curiosity import DOMAIN
from .flexibility import NAMES, BASE, model
from .core import require

INDEX = {x: i for i, x in enumerate(DOMAIN)}
FAMILIES = (*NAMES, 'affine', 'signed-threshold')
# Preserve the native hierarchy and allocate explicit mass to new representations.
DEFAULT = {**{k: .8 * v for k, v in BASE.items()}, 'affine': .1, 'signed-threshold': .1}


@lru_cache(maxsize=2)
def generated(name):
    """Synthesize distinct truth tables from a bounded, typed expression grammar."""
    tables = set()
    if name == 'affine':
        for mask in range(1, 64):
            for offset in (0, 1):
                tables.add(sum(((sum(x[j] for j in range(6) if mask >> j & 1)
                                  + offset) % 2) << i for i, x in enumerate(DOMAIN)))
    elif name == 'signed-threshold':
        for w in product((-1, 0, 1), repeat=6):
            if not any(w):
                continue
            scores = [sum(a*b for a, b in zip(w, x)) for x in DOMAIN]
            for t in range(min(scores)+1, max(scores)+1):
                tables.add(sum((s >= t) << i for i, s in enumerate(scores)))
    else:
        raise ValueError('unknown generated family')
    ordered = sorted(tables)
    columns = tuple(sum(1 << j for j, table in enumerate(ordered) if table >> i & 1)
                    for i in range(64))
    return (1 << len(ordered))-1, columns


@lru_cache(maxsize=512)
def fits(rows, expanded=True):
    out = []
    for name in FAMILIES if expanded else NAMES:
        if name in NAMES:
            evidence, probabilities = model(name, rows)
        else:
            state, columns = generated(name)
            initial = state.bit_count()
            for x, y in rows:
                col = columns[INDEX[x]]
                state &= col if y else ~col
            n = state.bit_count()
            evidence = n / initial
            probabilities = tuple((state & col).bit_count()/n for col in columns) if n else None
        out.append((name, evidence, probabilities))
    return tuple(out)


def predict(rows, prior, expanded=True):
    rows = tuple(sorted((tuple(x), y) for x, y in rows))
    names = FAMILIES if expanded else NAMES
    require(set(prior)==set(names) and all(0 < v <= 1 for v in prior.values())
            and abs(fsum(prior.values())-1)<1e-8, 'invalid strategy prior')
    available = fits(rows, expanded)
    masses = {name: prior[name]*ev for name, ev, _ in available}
    # Reserve independent unknown-rule mass: distinguish model consensus from fact.
    noise = .02 * 2.**(-len(rows))
    total = .98 * fsum(masses.values()) + noise
    posterior = {k: .98*v/total for k,v in masses.items()}
    unknown = noise/total
    p = [unknown*.5 + fsum(posterior[k]*ps[i] for k, _, ps in available if ps is not None)
         for i in range(64)]
    for x,y in rows:
        p[INDEX[x]] = float(y)
    return {'probabilities': p, 'weights': posterior, 'unknown': unknown,
            'leader': max(posterior, key=posterior.get) if max(posterior.values()) > unknown else None,
            'viable': [k for k,v in masses.items() if v > 0]}


def adapt_prior(prior, fit):
    """Bounded meta-learning of data-only representation weights, not source code."""
    mass = fsum(fit['weights'].values())
    if mass < .5:
        return dict(prior)
    return {k: .7*prior[k] + .2*fit['weights'][k]/mass + .1*DEFAULT[k]
            for k in FAMILIES}
