"""Target-free experiments across independent, deterministic six-bit sources."""
from functools import lru_cache
from fractions import Fraction
from itertools import combinations
import json

from .core import canonical, fingerprint, normalize, require, sequence, token
from .curiosity import DOMAIN, library
from .modes import Modes, REST, change, charge, save


@lru_cache(1)
def extended():
    """Append distinct count-based explanations to Julius's native truth tables."""
    base, columns = library()
    # Nonconstant symmetric functions depend on every selected coordinate.
    # With >=4 coordinates they cannot duplicate a native (<=3 input) rule.
    rules = []
    for size in range(4, 7):
        for axes in combinations(range(6), size):
            cells = [0] * (size + 1)
            for i, x in enumerate(DOMAIN):
                cells[sum(x[j] for j in axes)] |= 1 << i
            for table in range(1, (1 << len(cells)) - 1):
                rules.append(sum(c for k, c in enumerate(cells) if table >> k & 1))
    offset = base.bit_count()
    return (1 << (offset + len(rules))) - 1, {
        x: columns[x] | sum(1 << (offset+j) for j, rule in enumerate(rules) if rule >> i & 1)
        for i, x in enumerate(DOMAIN)
    }


def validate(sources, limit):
    require(type(limit) is int and 0 <= limit <= 64, 'limit')
    require(type(sources) is dict and 1 <= len(sources) <= 8, 'sources')
    clean = {}
    for name, spec in sources.items():
        require(token(name) and type(spec) is dict and set(spec) == {'known', 'allowed'}, 'source')
        known, allowed = spec['known'], spec['allowed']
        require(sequence(known) and sequence(allowed) and len(known)+len(allowed) <= 64, 'bounds')
        rows = []
        for row in known:
            require(sequence(row) and len(row) == 2, 'row')
            rows.append((normalize('bits', row[0]), normalize('bits', row[1], answer=True)))
        pool = [normalize('bits', x) for x in allowed]
        require(len(set(pool + [x for x, _ in rows])) == len(rows)+len(pool), 'overlap')
        clean[name] = dict(known=rows, allowed=pool)
    return clean


def fit(rows, expand=True):
    state, cols = extended() if expand else library()
    for x, y in rows:
        state &= cols[x] if y else ~cols[x]
    return state, cols


def forecasts(state, cols):
    """Unanimity only. An empty model set cannot justify any prediction."""
    return [int(state == state & cols[x]) if state and state & cols[x] in (0, state)
            else None for x in DOMAIN]


def score(state, cols, x, unknown):
    """Uniform model prior. Exclude the purchased label from both gains."""
    yes = state & cols[x]
    a, n = yes.bit_count(), state.bit_count()
    b = n - a
    resolved = squared = 0
    for t in unknown:
        if t == x:
            continue
        col = state & cols[t]
        c, both = col.bit_count(), (yes & col).bit_count()
        resolved += a * (both in (0, a)) + b * (c-both in (0, b))
        squared += (n*both-a*c)**2
    return Fraction(resolved, n), Fraction(squared, n*n*a*b), min(a, b)


def choices(name, spec, expand=True):
    state, cols = fit(spec['known'], expand)
    native = state & library()[0]
    unknown = [x for x in DOMAIN if 0 < state & cols[x] < state]
    n = state.bit_count()
    options = []
    for x in sorted(spec['allowed']):
        if x not in unknown:
            continue
        rank = score(state, cols, x, unknown)
        ones = (state & cols[x]).bit_count()
        support = (native & cols[x]).bit_count()
        options.append((rank, dict(source=name, input=x, votes=[n-ones, ones],
                        native_votes=[native.bit_count()-support, support],
                        expected_resolved=str(rank[0]), variance_drop=str(rank[1]),
                        prompt=f"What does {name} return for {''.join(map(str, x))}?")))
    status = ('inconsistent' if not state else 'identified' if n == 1 else
              'open' if options else 'no_allowed_split')
    return options, dict(status=status, models=n, native=native.bit_count(),
                         answers=forecasts(state, cols), gaps=len(unknown))


def decide(sources, expand=True, checks=None):
    """Prioritize discrimination, then try to falsify otherwise settled predictions."""
    if checks is None:
        checks = {}
    candidates, reports = [], {}
    for name in sorted(sources):
        options, reports[name] = choices(name, sources[name], expand)
        candidates.extend(options)
    best = max(candidates, key=lambda item: item[0])[1] if candidates else None
    if best:
        best['kind'] = 'split'
    challenges = []
    for name, report in reports.items():
        count = checks.get(name, 0)
        report['checks'] = count
        if report['status'] in ('identified', 'no_allowed_split'):
            spec = sources[name]
            if count < 3 and spec['allowed']:
                # Probe far from previous observations. Ties use canonical input order.
                def distance(x):
                    return min((sum(a != b for a, b in zip(x, t))
                                for t, _ in spec['known']), default=6)
                x = max(sorted(spec['allowed']), key=distance)
                y = report['answers'][DOMAIN.index(x)]
                votes = [0, 0]
                votes[y] = report['models']
                native = [0, 0]
                native[y] = report['native']
                challenges.append((count, name, dict(kind='check', source=name, input=x,
                    votes=votes, native_votes=native,
                    prompt=f"What does {name} return for {''.join(map(str, x))}?")))
            if count < 3:
                report['status'] = 'unchecked'
        report['provisional'] = report['answers']
        if count < 3:
            report['answers'] = [None] * len(DOMAIN)
    if not best and challenges:
        best = min(challenges)[2]
    return best, reports


def observe(sources, question, value):
    y = normalize('bits', value, answer=True)
    name, x = question['source'], tuple(question['input'])
    spec = sources[name]
    require(x in spec['allowed'], 'unapproved observation')
    spec['allowed'].remove(x)
    spec['known'].append((x, y))
    votes = question['votes']
    native = question['native_votes']
    return dict(question=question, value=y, remaining=votes[y],
                minority=votes[y] < votes[1-y],
                native_refuted=bool(sum(native) and not native[y]))


class Exploration(Modes):
    """Persist each issued probe before any external observation, under the shared allowance."""

    @staticmethod
    def _load(tx, key):
        db, instance = tx
        require(token(key), 'key')
        db.execute('CREATE TABLE IF NOT EXISTS explorations (id TEXT PRIMARY KEY, body BLOB, anchor TEXT)')
        row = db.execute('SELECT body,anchor FROM explorations WHERE id=?', (key,)).fetchone()
        if row is None:
            return None
        body, anchor = row
        d = json.loads(body)
        require(canonical(d) == body and fingerprint([instance, 'explore-v1', key, d]) == anchor,
                'exploration drift')
        return dict(d, anchor=anchor)

    @staticmethod
    def _advance(tx, state, key, sources, trace, limit):
        checks = {name: sum(t['question']['kind'] == 'check' and t['question']['source'] == name
                            for t in trace) for name in sources}
        question, reports = decide(sources, checks=checks)
        if question is None:
            reason = 'no_more_probes'
        elif len(trace) >= limit or state['spent']['exploratory'] >= state['limits']['exploratory']:
            reason, question = 'budget', None
        else:
            reason = 'ask'
            charge(state)
        if question is None:
            change(state, REST)
        d = dict(sources=sources, trace=trace, limit=limit, reports=reports,
                 question=question, reason=reason)
        db, instance = tx
        anchor = fingerprint([instance, 'explore-v1', key, d])
        db.execute('INSERT OR REPLACE INTO explorations VALUES (?,?,?)', (key, canonical(d), anchor))
        save(tx, state)
        return dict(json.loads(canonical(d)), anchor=anchor)

    def start(self, key, sources, limit, expected):
        clean = validate(sources, limit)
        require(token(expected), 'control')
        with self.transaction(True, expected) as (tx, state, _):
            require(state['mode'] == 'exploratory', 'wrong mode')
            require(self._load(tx, key) is None, 'duplicate exploration')
            return self._advance(tx, state, key, clean, [], limit)

    def inspect(self, key):
        with self.transaction(True) as (tx, _, _):
            d = self._load(tx, key)
            require(d is not None, 'unknown exploration')
            return d

    def answer(self, key, anchor, source, value, expected):
        require(token(expected), 'control')
        with self.transaction(True, expected) as (tx, state, _):
            require(state['mode'] == 'exploratory', 'wrong mode')
            d = self._load(tx, key)
            require(d and d['anchor'] == anchor and d['question'] and
                    d['question']['source'] == source, 'stale or mismatched observation')
            clean = validate(d['sources'], d['limit'])
            d['trace'].append(observe(clean, d['question'], value))
            return self._advance(tx, state, key, clean, d['trace'], d['limit'])

    def run(self, key, observe_one):
        """A trusted host supplies a single-label callback. Resume pending work on reopen."""
        d = self.inspect(key)
        while d['question']:
            status = self.status()
            require(status['mode'] == 'exploratory', 'wrong mode')
            q = d['question']
            y = observe_one(q['source'], tuple(q['input']))
            d = self.answer(key, d['anchor'], q['source'], y, status['anchor'])
        return d
