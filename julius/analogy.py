"""Cross-domain classification by structural alignment of learned six-bit relations."""
import json
from itertools import product

from .core import canonical, fingerprint, normalize, require, sequence, token
from .flexibility import INDEX, adapt
from .curiosity import DOMAIN
from .modes import Modes, charge, finish, save

DOMAINS = ('bits', 'numbers', 'grids')
MAPS = tuple(product(range(6), (1, -1), (0, 1)))


def item(domain, raw):
    x = normalize(domain, raw)
    if domain == 'numbers':
        require(len(x) == 7, 'seven readings required')
    if domain == 'grids':
        require(7 in (len(x), len(x[0])), 'one grid axis must have length seven')
    return x


def changes(values):
    return tuple(int(a < b) for a, b in zip(values, values[1:]))


def views(domain, x):
    """Alternative, label-free ways to read the same object."""
    if domain == 'bits':
        return {'bits': x}
    if domain == 'numbers':
        return {'value': changes(x), 'magnitude': changes(tuple(map(abs, x)))}
    out = {}
    for axis, lines in [('rows', x), ('columns', tuple(zip(*x)))]:
        if len(lines) == 7:
            out[axis+'-area'] = changes([sum(v != 0 for v in row) for row in lines])
            out[axis+'-colors'] = changes([len(set(row)-{0}) for row in lines])
    return out


def align(x, mapping):
    start, step, flip = mapping
    return tuple(x[(start+step*j) % 6] ^ flip for j in range(6))


def labeled(domain, rows, low, high):
    require(domain in DOMAINS and sequence(rows) and low <= len(rows) <= high, 'examples')
    out = []
    for pair in rows:
        require(sequence(pair) and len(pair) == 2, 'pair')
        out.append((item(domain, pair[0]), normalize('bits', pair[1], answer=True)))
    require(len(set(x for x, _ in out)) == len(out), 'duplicate inputs')
    return out


def encodings(domain, inputs):
    readings = [views(domain, x) for x in inputs]
    names = sorted(set.intersection(*(set(r) for r in readings)))
    require(names, 'no common reading')
    return {k: [r[k] for r in readings] for k in names}


def learn(domain, rows):
    """Compile donor-only predictions. Receiving observations cannot change these."""
    samples = labeled(domain, rows, 8, 64)
    require(len({y for _, y in samples}) == 2, 'donor needs both labels')
    encoded = encodings(domain, [x for x, _ in samples])
    models = []
    for name, keys in encoded.items():
        pairs = list(zip(keys, [y for _, y in samples], strict=True))
        distinct = dict(pairs)
        if len(distinct) < 8 or any(distinct[x] != y for x, y in pairs):
            continue
        fitted = adapt(list(distinct.items()))
        if fitted['reason'] == 'no_consistent_strategy':
            continue
        models.append(dict(view=name, strategy=fitted['strategy'], answers=fitted['answers'],
                           observed=sorted(INDEX[x] for x in distinct)))
    return dict(domain=domain, models=models, training=fingerprint(samples))


def consensus(columns, size):
    if not columns:
        return [None]*size
    return [vs[0] if len(set(vs)) == 1 else None for vs in zip(*columns, strict=True)]


def local(domain, rows, inputs):
    """Receiver-only estimates, with no donor weights or labels."""
    features = encodings(domain, [x for x, _ in rows])
    answers = []
    for name, values in features.items():
        pairs = list(zip(values, [y for x, y in rows], strict=True))
        distinct = dict(pairs)
        if any(distinct[x] != y for x, y in pairs):
            continue
        fitted = adapt(list(distinct.items()))
        if fitted['reason'] != 'no_consistent_strategy':
            answers.append([fitted['answers'][INDEX[views(domain, x)[name]]] for x in inputs])
    return consensus(answers, len(inputs))


def reconcile(here, analogy):
    """A surviving analogy may fill a gap. Direct disagreements are withheld."""
    if here is None:
        return analogy, 'transfer' if analogy is not None else 'held'
    if analogy is None:
        return here, 'local'
    return (here, 'agreement') if here == analogy else (None, 'conflict')


def receive(bank, domain, support, check, inputs, *, mappings=MAPS):
    """Freeze compatible alignments on support. Challenge the entire ensemble once."""
    require(domain in DOMAINS and domain != bank['domain'], 'need different domains')
    support = labeled(domain, support, 5, 64)
    check = labeled(domain, check, 3, 64)
    require(sequence(inputs) and 1 <= len(inputs) <= 128, 'prediction inputs')
    xs = [x for x, _ in support+check]+[item(domain, x) for x in inputs]
    require(len(set(xs)) == len(xs), 'partition overlap')
    # Use only support to determine available encoders. A prediction cannot change the fit.
    candidates = encodings(domain, xs[:len(support)])
    rest = [views(domain, x) for x in xs[len(support):]]
    require(all(set(candidates) <= set(r) for r in rest), 'inconsistent receiver axes')
    labels = [y for _, y in support]
    audit = [y for _, y in check]
    fits, predictions = [], []
    independent = True
    for name, keys in candidates.items():
        for mapping in mappings:
            known = [INDEX[align(x, mapping)] for x in keys]
            if len(set(known)) != len(known):
                continue
            checks = [INDEX[align(r[name], mapping)] for r in rest[:len(check)]]
            for model in bank['models']:
                answers = model['answers']
                paired = list(zip(known, labels, strict=True))
                if any(answers[i] is not None and answers[i] != y for i, y in paired):
                    continue
                matched = sum(answers[i] is not None for i in known)
                if matched < len(known):
                    # Complete partial tables only with genuine observations from both sides.
                    if matched < 5:
                        continue
                    union = {DOMAIN[i]: answers[i] for i in model['observed']}
                    union.update((DOMAIN[i], y) for i, y in paired)
                    joint = adapt(list(union.items()))
                    if joint['reason'] == 'no_consistent_strategy':
                        continue
                    answers = joint['answers']
                if len(set(known+checks)) != len(known)+len(checks):
                    independent = False
                fits.append(dict(donor=model['view'], receiver=name, matched=matched, start=mapping[0],
                                 step=mapping[1], flip=mapping[2], strategy=model['strategy']))
                predictions.append([answers[INDEX[align(r[name], mapping)]] for r in rest])
    combined = consensus(predictions, len(rest))
    trial, proposed = combined[:len(audit)], combined[len(audit):]
    if not fits:
        reason = 'no_alignment'
    elif not independent:
        reason = 'repeated_structure'
    elif len(set(audit)) != 2:
        reason = 'insufficient_contrast'
    elif any(p is not None and p != y for p, y in zip(trial, audit, strict=True)):
        reason = 'contradiction'
    elif None in trial:
        reason = 'unresolved_check'
    else:
        reason = 'accepted'
    transferred = proposed if reason == 'accepted' else [None]*len(inputs)
    here = local(domain, support+check, xs[len(support)+len(check):])
    merged = [reconcile(a, b) for a, b in zip(here, transferred, strict=True)]
    return dict(reason=reason, alignments=fits, check_predictions=trial,
                local=here, transferred=transferred, answers=[a for a, _ in merged],
                provenance=[source for _, source in merged])


def solve(request):
    require(type(request) is dict and set(request) == {'donor', 'receiver'}, 'request')
    donor, receiver = request['donor'], request['receiver']
    require(type(donor) is dict and set(donor) == {'domain', 'rows'}, 'donor')
    require(type(receiver) is dict and set(receiver) == {'domain', 'support', 'check', 'inputs'},
            'receiver')
    return receive(learn(**donor), **receiver)


class Library(Modes):
    """Store learned representations separately from evaluation requests."""

    def store(self, key, domain, rows, expected):
        require(token(key) and token(expected), 'receipt')
        bank = learn(domain, rows)
        require(bank['models'], 'no transferable representation')
        with self.transaction(True, expected) as (tx, state, _):
            require(state['mode'] == 'consolidation', 'enter consolidation mode')
            db, instance = tx
            db.execute('CREATE TABLE IF NOT EXISTS analogies (id TEXT PRIMARY KEY, body BLOB, anchor TEXT)')
            require(db.execute('SELECT 1 FROM analogies WHERE id=?', (key,)).fetchone() is None,
                    'duplicate donor')
            anchor = fingerprint([instance, 'analogy-v1', key, bank])
            db.execute('INSERT INTO analogies VALUES (?,?,?)', (key, canonical(bank), anchor))
            charge(state)
            finish(state)
            save(tx, state)
            return dict(key=key, anchor=anchor, representations=len(bank['models']))

    def apply(self, key, anchor, request):
        require(token(key) and token(anchor) and type(request) is dict and
                set(request) == {'domain', 'support', 'check', 'inputs'}, 'receiver request')
        with self.transaction() as (tx, _, _):
            db, instance = tx
            require(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='analogies'").fetchone(),
                    'no donors')
            row = db.execute('SELECT body,anchor FROM analogies WHERE id=?', (key,)).fetchone()
            require(row and row[1] == anchor, 'unknown or stale donor')
            bank = json.loads(row[0])
            require(canonical(bank) == row[0] and
                    fingerprint([instance, 'analogy-v1', key, bank]) == anchor, 'donor drift')
        return receive(bank, **request)
