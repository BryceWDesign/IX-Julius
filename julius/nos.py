"""Exact partition reduction and controller-local replay caching."""
from functools import lru_cache
from .simulation import plan as original
from .curiosity import select, DOMAIN, library
from .core import require, fingerprint, canonical
from .consolidation import Memory, replay, merge
from .questions import Questions
from .modes import change, charge, save, REST


def plan(rows, targets, forbidden=(), depth=2, fixed=False):
    if type(depth) is not int or depth not in (1, 2) or fixed is not False:
        return original(rows, targets, forbidden, depth, fixed)
    require(len(targets) > 0, 'missing goals')
    out = select(rows, targets, forbidden, 'none')
    n = out['models']
    if not n:
        return out
    if None not in out['answers']:
        return dict(out, reason='resolved')

    state, cols = library()
    blocked = set(map(tuple, targets)) | set(map(tuple, forbidden))
    for x, y in rows:
        key = tuple(x)
        blocked.add(key)
        state &= cols[key] if y else ~cols[key]

    # Identical or complementary votes induce the same two children.
    # Keep the first input in domain order to preserve all tie breaks.
    partitions = {}
    for x in DOMAIN:
        if x not in blocked:
            yes = state & cols[x]
            if yes and yes != state:
                partitions.setdefault(min(yes, state ^ yes), (x, yes))
    goals = [state & cols[tuple(t)] for t, a in zip(targets, out['answers']) if a is None]
    leaves = {}

    def leaf(mask):
        if mask not in leaves:
            leaves[mask] = 4 * mask.bit_count() * sum(0 < mask & c < mask for c in goals)
        return leaves[mask]

    def follow(mask):
        best = (leaf(mask), 0, ())
        if depth == 2 and best[0]:
            size = mask.bit_count()
            for x, col in partitions.values():
                hi = mask & col
                if hi and hi != mask:
                    loss = size + leaf(hi) + leaf(mask ^ hi)
                    if loss < best[0]:
                        best = (loss, size, x)
        return best

    stop = leaf(state)
    best = (stop, 0, (), (), ())
    for x, yes in partitions.values():
        a, b, left = follow(state ^ yes)
        c, d, right = follow(yes)
        best = min(best, (n+a+c, n+b+d, x, left, right))
    loss, count, first, left, right = best
    sim = dict(horizon=depth, fixed=False, denominator=n, stop4=stop,
               projected4=loss, question_mass=count, leaves=len(leaves), hypothetical=[])
    if not first:
        return dict(out, reason='no_net_gain', simulation=sim)
    yes = (cols[first] & state).bit_count()
    votes = [n-yes, yes]
    sim['hypothetical'] = [dict(reply=i, models=votes[i], next=x or None)
                           for i, x in enumerate((left, right))]
    return dict(out, reason='ask', question=first, votes=votes, simulation=sim,
                prompt='What output does the system produce for '+''.join(map(str, first))+'?')


def _check(raw):
    import json
    return tuple((tuple(x), y) for x, y in replay(json.loads(raw)))


class AcceleratedMemory(Memory):
    """Only replay of a previously verified immutable episode can be skipped."""
    def __init__(self, path, capacity=32):
        super().__init__(path)
        require(type(capacity) is int and 0 <= capacity <= 128, 'cache capacity')
        self._cached = lru_cache(maxsize=capacity)(_check)

    def stats(self):
        return self._cached.cache_info()._asdict()

    def clear(self):
        self._cached.cache_clear()

    def _build(self, tx, keys):
        episodes, refs = [], []
        version = None
        for key in sorted(keys):
            # Never cache the database lookup, receipt check or job liveness.
            pair = Questions._load(self, tx, key)
            require(pair is not None, 'missing history')
            d, a = pair
            require(version in (None, d['source']), 'mixed sources')
            version = d['source']
            episodes.append(self._cached(canonical(d)))
            refs.append([key, a])
        return dict(source=version, refs=refs, rows=merge(episodes))

    def _advance(self, tx, s, key, d):
        db, instance = tx
        horizon = min(2, d['limit']-len(d['replies']), s['limits']['exploratory']-s['spent']['exploratory'])
        d['decision'] = plan(d['known']+d['replies'], d['targets'], d['forbidden'], horizon)
        if d['decision']['question'] is None:
            change(s, REST)
        else:
            charge(s)
        a = fingerprint([instance, 'questions-v1', key, d])
        db.execute('INSERT OR REPLACE INTO questions VALUES (?,?,?)', (key, canonical(d), a))
        save(tx, s)
        return self._view((d, a))
