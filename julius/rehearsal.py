"""Filter and replay observations before transferring to a fresh inquiry."""
from .core import require, token
from .curiosity import select


def merge(episodes):
    index = {}
    for rows in episodes:
        select(rows, method='none')
        for x, y in rows:
            key = tuple(x)
            require(index.setdefault(key, y) == y, 'conflicting histories')
    require(index, 'empty history')
    return [[list(x), y] for x, y in sorted(index.items())]


def transfer(history, origin, rows, source, targets, forbidden=()):
    require(token(origin) and token(source) and targets, 'versions and targets')
    select(rows, targets, forbidden, 'none')
    fresh = list(rows)
    if origin != source:
        return fresh, 'version_changed'
    known = {tuple(x): y for x, y in rows}
    blocked = set(map(tuple, targets)) | set(map(tuple, forbidden))
    extra = []
    for x, y in merge([history]):
        key = tuple(x)
        if key in blocked:
            continue
        if key in known:
            if known[key] != y:
                return fresh, 'contradiction'
        else:
            extra.append([x, y])
    if not extra:
        return fresh, 'nothing_new'
    if not select(fresh+extra, targets, forbidden, 'none')['models']:
        return fresh, 'incompatible'
    return fresh+extra, 'reused'
