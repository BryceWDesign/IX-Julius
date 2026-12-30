"""Online representation selection for deterministic six-bit classification.

Each episode fits fresh output tables. Only representation weights persist.
"""
from functools import lru_cache
from itertools import combinations
import json
from math import isfinite, fsum

from .core import canonical, fingerprint, normalize, require, sequence, token
from .curiosity import DOMAIN, library
from .exploration import Exploration, extended, validate
from .modes import Modes, charge, finish, save

# Include coordinate zero on the left to avoid duplicate partitions under exchange.
PARTITIONS = {'group-' + ''.join(map(str, axes)): axes
              for axes in combinations(range(6), 3) if 0 in axes}
NAMES = ('local', 'count', *PARTITIONS)
BASE = {k: 1/3 if k in ('local', 'count') else 1/30 for k in NAMES}
INDEX = {x: i for i, x in enumerate(DOMAIN)}
RETENTION = 0.85
THRESHOLD = 0.90
GATE = dict(memory=.45, fresh=.45, noise=.10)


@lru_cache(None)
def cells(name):
    axes = PARTITIONS[name]
    def cell(x):
        left = sum(x[i] for i in axes)
        return 4*left + sum(x) - left
    return tuple(map(cell, DOMAIN))


def model(name, rows):
    """Return evidence probability and conditional predictions, or zero on contradiction."""
    if name in PARTITIONS:
        encoding = cells(name)
        table = {}
        for x, y in rows:
            cell = encoding[INDEX[x]]
            if table.setdefault(cell, y) != y:
                return 0., None
        # Unobserved cells have independent fair labels.
        return 2.**(-len(table)), tuple(table.get(c, .5) for c in encoding)
    state, cols = extended()
    native, _ = library()
    state &= native if name == 'local' else ~native
    initial = state.bit_count()
    for x, y in rows:
        state &= cols[x] if y else ~cols[x]
    n = state.bit_count()
    if not n:
        return 0., None
    return n/initial, tuple((state & cols[x]).bit_count()/n for x in DOMAIN)


def infer(rows, prior=None):
    """Validated observations only. Queries and evaluation labels are unnecessary."""
    rows = validate({'task': dict(known=rows, allowed=[])}, 0)['task']['known']
    if prior is None:
        prior = BASE
    require(type(prior) is dict and set(prior) == set(NAMES) and
            all(type(w) in (int, float) and 0 <= w <= 1 and isfinite(w) for w in prior.values())
            and abs(sum(prior.values())-1) < 1e-9, 'prior')
    fits = {k: model(k, rows) for k in NAMES}
    mass = {k: prior[k]*fits[k][0] for k in NAMES}
    total = sum(mass.values())
    if not total:
        return dict(evidence=0., strategy=None, weights={}, answers=[None]*64, probabilities=[None]*64,
                    viable=[], reason='no_consistent_strategy')
    weights = {k: v/total for k, v in mass.items()}
    viable = [k for k in NAMES if weights[k]]
    probabilities = [round(sum(weights[k]*fits[k][1][j] for k in viable), 12)
                     for j in range(64)]
    answers = [1 if p >= THRESHOLD else 0 if p <= round(1-THRESHOLD, 12) else None
               for p in probabilities]
    return dict(evidence=total, strategy=max(weights, key=weights.get), weights=weights, viable=viable,
                probabilities=probabilities, answers=answers, reason='fit')


def update(prior, result):
    """A change hazard restores support for discarded strategies at episode boundaries."""
    posterior = result['weights'] or prior
    return {k: RETENTION*posterior[k]+(1-RETENTION)*BASE[k] for k in NAMES}


def adapt(rows, prior=None, gate=None):
    """Compare predictive evidence for transfer, a new start and unrelated labels."""
    gate = GATE if gate is None else gate
    require(type(gate) is dict and set(gate) == set(GATE) and
            all(type(v) in (int, float) and 0 < v <= 1 for v in gate.values()) and
            abs(sum(gate.values()) - 1) < 1e-9, 'gate')
    warm, fresh = infer(rows, prior), infer(rows)
    mass = dict(memory=gate['memory']*warm['evidence'],
                fresh=gate['fresh']*fresh['evidence'], noise=gate['noise']*2.**(-len(rows)))
    total = fsum(mass.values())
    mix = {k: v/total for k, v in mass.items()}
    # Reserve restart mass to prevent a permanent decision after a single episode.
    following = {k: .94*mix[k] + .06*GATE[k] for k in GATE}
    weights = {k: mix['memory']*warm['weights'].get(k, 0.) +
               mix['fresh']*fresh['weights'].get(k, 0.) for k in NAMES}
    leader = max(weights, key=weights.get)
    strategy = leader if weights[leader] > mix['noise'] else None
    known = {normalize('bits', x): y for x, y in rows}
    probabilities = []
    for j, x in enumerate(DOMAIN):
        p = mix['noise']*.5
        for key, fit in (('memory', warm), ('fresh', fresh)):
            if mix[key]:
                p += mix[key]*fit['probabilities'][j]
        probabilities.append(known.get(x, round(p, 12)))
    answers = [1 if p >= THRESHOLD else 0 if p <= round(1-THRESHOLD, 12) else None
               for p in probabilities]
    reason = 'fit' if strategy else ('uncertain' if fresh['weights'] else 'no_consistent_strategy')
    return dict(strategy=strategy, weights=weights, viable=fresh['viable'], probabilities=probabilities,
                answers=answers, reason=reason, mixture=mix, next_gate=following,
                next_prior=update(BASE if prior is None else prior, warm))


def episode(rows, prior=None, gate=None):
    """Record the entire prediction-before-observation trajectory."""
    rows = validate({'task': dict(known=rows, allowed=[])}, 0)['task']['known']
    require(rows, 'empty task')
    prior = BASE if prior is None else prior
    previous = adapt([], prior, gate)
    trail = []
    for i, (x, y) in enumerate(rows):
        current = adapt(rows[:i+1], prior, gate)
        old = previous['strategy']
        trail.append(dict(input=x, before=old, probability=previous['probabilities'][INDEX[x]],
                          observed=y, after=current['strategy'],
                          refuted=old is not None and old not in current['viable']))
        previous = current
    return dict(prior=dict(prior), result=previous, trace=trail, next_prior=previous['next_prior'], next_gate=previous['next_gate'])


class Learner(Modes):
    """One atomic consolidation per unique task in a trusted local modes store."""

    @staticmethod
    def _read(tx, stream):
        db, instance = tx
        require(token(stream), 'stream')
        db.execute('CREATE TABLE IF NOT EXISTS strategies (stream TEXT PRIMARY KEY, body BLOB, anchor TEXT)')
        row = db.execute('SELECT body,anchor FROM strategies WHERE stream=?', (stream,)).fetchone()
        if row is None:
            return dict(tasks=[], imports=[], prior=dict(BASE), gate=dict(GATE))
        body, anchor = row
        data = json.loads(body)
        require(canonical(data) == body and anchor == fingerprint([instance, 'strategy-v1', stream, data]),
                'strategy memory drift')
        return data

    def inspect(self, stream):
        with self.transaction(True) as (tx, _, _):
            return self._read(tx, stream)

    def learn(self, stream, task, expected, *, rows=None, exploration=None):
        require(token(expected) and token(task) and (rows is None) != (exploration is None), 'request')
        with self.transaction(True, expected) as (tx, state, _):
            require(state['mode'] == 'consolidation', 'enter consolidation mode')
            data = self._read(tx, stream)
            require(len(data['tasks']) < 256 and task not in data['tasks'], 'duplicate or full stream')
            if exploration is not None:
                require(sequence(exploration) and len(exploration) == 2 and
                        all(token(v) for v in exploration), 'exploration reference')
                key, source = exploration
                reference = fingerprint([key, source])
                require(reference not in data['imports'], 'duplicate source')
                data['imports'].append(reference)
                record = Exploration._load(tx, key)
                require(record and not record['question'] and source in record['sources'],
                        'unavailable exploration')
                rows = record['sources'][source]['known']
            result = episode(rows, data['prior'], data['gate'])
            data['gate'] = result['next_gate']
            data['prior'] = result['next_prior']
            data['tasks'].append(task)
            charge(state)
            finish(state)
            control = save(tx, state)
            db, instance = tx
            anchor = fingerprint([instance, 'strategy-v1', stream, data])
            db.execute('INSERT OR REPLACE INTO strategies VALUES (?,?,?)', (stream, canonical(data), anchor))
            return dict(result, task=task, stream=stream, control=control['anchor'], anchor=anchor)
