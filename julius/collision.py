"""Sequential supervision of frozen analogy forecasts and bounded causal interventions."""
from itertools import combinations, product
import json

from .analogy import solve, views
from .core import canonical, fingerprint, normalize, require, sequence, token
from .modes import Modes, charge, finish, save


def proposals(request):
    result = solve(request)
    base = result['answers']
    rules = {'original': base, 'local': result['local'], 'transfer': result['transferred']}
    for name, values in list(rules.items()):
        rules['invert-'+name] = [None if v is None else 1-v for v in values]
    receiver = request['receiver']
    readings = [views(receiver['domain'], normalize(receiver['domain'], x))
                for x in receiver['inputs']]
    for name in sorted(set.intersection(*(set(r) for r in readings))):
        for j, polarity in product(range(6), (0, 1)):
            rules[f'flip-{name}-{j}-if-{polarity}'] = [
                None if v is None else v ^ int(r[name][j] == polarity)
                for v, r in zip(base, readings, strict=True)]
    return rules


class Monitor:
    """Each call to observe scores the previous decision, then advances one step."""

    def __init__(self, request):
        self.rules = proposals(request)
        self.active = 'original'
        self.pending = None
        self.trace = []
        self.start = 0
        self.repaired = False
        self.passed = 0

    def next(self):
        i = len(self.trace)
        require(i < len(self.rules['original']), 'stream complete')
        votes = {k: self.rules[k][i] for k in ('original', 'local', 'transfer')}
        return dict(index=i, policy=self.active, pending=self.pending, votes=votes,
                    answer=self.rules[self.active][i] if self.active else None)

    def observe(self, y):
        y = normalize('bits', y, answer=True)
        row = self.next()
        i = row['index']
        row.update(observed=y, event='observe',
                   contradicted=[k for k, v in row['votes'].items() if v is not None and v != y])
        self.trace.append(row)
        if self.active:
            if row['answer'] is not None and row['answer'] != y:
                row['event'] = 'suspend' if not self.repaired else 'rollback'
                self.active = None
                self.start = i
        elif self.pending:
            if self.rules[self.pending][i] != y:
                row['event'] = 'reject'
                self.pending = None
                self.start = i
            else:
                self.passed += 1
                if self.passed == 4:
                    row['event'] = 'promote'
                    self.active, self.pending = self.pending, None
                    self.repaired = True
        elif i-self.start >= 3:
            # Fit only the last four observations. The next four are untouched.
            batch = self.trace[-4:]
            fitting = [k for k, values in self.rules.items()
                       if all(values[r['index']] == r['observed'] for r in batch)]
            if fitting:
                self.pending = fitting[0]
                self.passed = 0
                row.update(event='propose', candidates=fitting)
        return dict(row)

    def report(self):
        upcoming = self.next() if len(self.trace) < len(self.rules['original']) else None
        return dict(trace=[dict(row) for row in self.trace], upcoming=upcoming, active=self.active, pending=self.pending)


def replay(request, feedback):
    require(sequence(feedback) and len(feedback) <= 128, 'feedback')
    monitor = Monitor(request)
    for y in feedback:
        monitor.observe(y)
    return monitor.report()


class Watch(Modes):
    """Use a separate trusted experimental store. Persist only requests and observed labels."""

    def inspect(self, key):
        require(token(key), 'identity')
        with self.transaction() as (tx, _, _):
            db, instance = tx
            require(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='watches'").fetchone(),
                    'unknown stream')
            row = db.execute('SELECT body,anchor FROM watches WHERE id=?', (key,)).fetchone()
            require(row, 'unknown stream')
            body, anchor = row
            data = json.loads(body)
            require(canonical(data) == body and anchor == fingerprint([instance, 'watch-v1', key, data]),
                    'altered stream')
            return dict(replay(**data), receipt=anchor)

    def step(self, key, expected, *, request=None, receipt=None, label=None):
        require(token(key) and token(expected), 'identity')
        with self.transaction(True, expected) as (tx, state, _):
            require(state['mode'] == 'experimental', 'enter experimental mode')
            db, instance = tx
            db.execute('CREATE TABLE IF NOT EXISTS watches (id TEXT PRIMARY KEY, body BLOB, anchor TEXT)')
            row = db.execute('SELECT body,anchor FROM watches WHERE id=?', (key,)).fetchone()
            if row is None:
                require(request is not None and receipt is None and label is None, 'unknown stream')
                data = dict(request=request, feedback=[])
            else:
                body, anchor = row
                data = json.loads(body)
                require(request is None and anchor == receipt and canonical(data) == body and
                        anchor == fingerprint([instance, 'watch-v1', key, data]), 'stale or altered stream')
                data['feedback'].append(normalize('bits', label, answer=True))
            report = replay(**data)
            anchor = fingerprint([instance, 'watch-v1', key, data])
            db.execute('INSERT OR REPLACE INTO watches VALUES (?,?,?)', (key, canonical(data), anchor))
            charge(state)
            finish(state)
            save(tx, state)
            return dict(report, receipt=anchor)


def intervene(spec):
    """Evaluate minimal interventions for a deterministic Boolean structural model."""
    require(type(spec) is dict and set(spec) ==
            {'roots','equations','allowed','goal','protected'}, 'model fields')
    roots, equations = spec['roots'], spec['equations']
    require(type(roots) is dict and 1 <= len(roots) <= 16 and all(token(k) for k in roots), 'roots')
    for v in roots.values():
        normalize('bits', v, answer=True)
    require(sequence(equations) and 1 <= len(equations) <= 32, 'equations')
    names = set(roots)
    program = []
    for eq in equations:
        require(type(eq) is dict and set(eq) == {'node','parents','table'}, 'equation')
        node, parents, table = eq['node'], eq['parents'], eq['table']
        require(token(node) and node not in names and sequence(parents) and 1 <= len(parents) <= 5
                and all(token(k) and k in names for k in parents) and
                len(set(parents)) == len(parents), 'topological order')
        require(sequence(table) and len(table) == 2**len(parents)
                and all(type(v) is int and v in (0, 1) for v in table), 'truth table')
        names.add(node)
        program.append((node, parents, table))
    allowed, protected, goal = spec['allowed'], spec['protected'], spec['goal']
    for group in (allowed, protected):
        require(sequence(group) and len(group) <= len(names) and
                all(token(k) and k in names for k in group) and len(set(group)) == len(group), 'nodes')
    require(len(allowed) <= 16 and type(goal) is dict and goal and set(goal) <= names and
            not set(goal).intersection(allowed) and not set(goal).intersection(protected), 'goal')
    for v in goal.values():
        normalize('bits', v, answer=True)

    def simulate(actions):
        values = dict(roots)
        values.update(actions)
        for node, parents, table in program:
            if node not in actions:
                index = 0
                for p in parents:
                    index = 2*index + values[p]
                values[node] = table[index]
        return values

    baseline = simulate({})
    attempts = []
    solutions = []
    for size in range(3):
        for subset in combinations(sorted(allowed), size):
            # With a fixed baseline a downstream clamp may need to preserve its old value.
            for bits in product((0, 1), repeat=size):
                actions = dict(zip(subset, bits, strict=True))
                state = simulate(actions)
                met = all(state[k] == v for k, v in goal.items())
                harms = [k for k in protected if state[k] != baseline[k]]
                attempts.append(dict(actions=actions, goal_met=met, violations=harms,
                                     changes={k:v for k, v in state.items() if v != baseline[k]}))
                if met and not harms:
                    solutions.append(actions)
        if solutions:
            break
    return dict(baseline=baseline, minimal=solutions, attempts=attempts)
