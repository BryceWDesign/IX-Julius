"""Exact finite-horizon experiment design. No environment or label callback."""
from functools import lru_cache
from .core import require
from .curiosity import DOMAIN, library, select


def plan(rows, targets, forbidden=(), depth=2, fixed=False):
    require(type(depth) is int and depth in (0, 1, 2) and type(fixed) is bool, 'horizon')
    require(len(targets) > 0, 'missing goals')
    out = select(rows, targets, forbidden, 'none')
    n = out['models']
    if not n:
        return out
    if None not in out['answers']:
        return dict(out, reason='resolved')
    if not depth:
        return dict(out, reason='budget')

    state, cols = library()
    for x, y in rows:
        state &= cols[tuple(x)] if y else ~cols[tuple(x)]
    blocked = set(map(tuple, targets)) | set(map(tuple, forbidden))
    blocked.update(tuple(x) for x, _ in rows)
    pool = [x for x in DOMAIN if x not in blocked and 0 < state & cols[x] < state]
    goals = [cols[tuple(t)] for t, a in zip(targets, out['answers']) if a is None]

    @lru_cache(None)
    def leaf(mask):
        return 4 * mask.bit_count() * sum(0 < mask & c < mask for c in goals)

    def split(mask, x):
        yes = mask & cols[x]
        return mask ^ yes, yes

    def cost(mask, x):
        lo, hi = split(mask, x)
        return mask.bit_count() + leaf(lo) + leaf(hi)

    @lru_cache(None)
    def follow(mask):
        best = (leaf(mask), 0, ())
        if depth == 2 and best[0]:
            for x in pool:
                if 0 < mask & cols[x] < mask:
                    best = min(best, (cost(mask, x), mask.bit_count(), x))
        return best

    best = (leaf(state), 0, (), (), ())
    for x in pool:
        lo, hi = split(state, x)
        if fixed:
            best = min(best, (cost(state, x), n, x, (), ()))
            if depth == 2:
                for y in pool:
                    if y > x:
                        best = min(best, (n + cost(lo, y) + cost(hi, y), 2*n, x, y, y))
        else:
            a, b, left = follow(lo)
            c, d, right = follow(hi)
            best = min(best, (n+a+c, n+b+d, x, left, right))
    loss, count, first, left, right = best
    sim = dict(horizon=depth, fixed=fixed, denominator=n, stop4=leaf(state),
               projected4=loss, question_mass=count, leaves=leaf.cache_info().misses,
               hypothetical=[])
    leaf.cache_clear()
    follow.cache_clear()
    if not first:
        return dict(out, reason='no_net_gain', simulation=sim)
    votes = [m.bit_count() for m in split(state, first)]
    sim['hypothetical'] = [dict(reply=i, models=votes[i], next=x or None)
                           for i, x in enumerate((left, right))]
    return dict(out, reason='ask', question=first, votes=votes, simulation=sim,
                prompt='What output does the system produce for '+''.join(map(str, first))+'?')
