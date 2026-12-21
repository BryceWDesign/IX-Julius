"""Bounded decision lifecycle for deterministic, single-environment episodes."""
from dataclasses import dataclass
from enum import Enum
import hashlib
import json


class ContractError(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise ContractError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':')).encode()


def fingerprint(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def sequence(x):
    return type(x) in (tuple, list)


def token(x):
    return type(x) is str and 0 < len(x) <= 160 and x.strip() == x


def normalize(domain, x, *, answer=False):
    if domain == 'grids':
        require(sequence(x) and 1 <= len(x) <= 30, 'grid height')
        require(sequence(x[0]) and 1 <= len(x[0]) <= 30, 'grid width')
        require(all(sequence(r) and len(r) == len(x[0]) and
                    all(type(v) is int and 0 <= v <= 9 for v in r) for r in x), 'grid cells')
        return tuple(map(tuple, x))
    require(domain in ('bits', 'numbers'), 'domain')
    if answer:
        require(type(x) is int and (x in (0, 1) if domain == 'bits' else abs(x) <= 10**9), 'answer')
        return x
    require(sequence(x) and (len(x) == 6 if domain == 'bits' else 2 <= len(x) <= 8), 'input length')
    require(all(type(v) is int and (v in (0, 1) if domain == 'bits' else abs(v) <= 6)
                for v in x), 'input values')
    return tuple(x)


@dataclass(frozen=True)
class Limits:
    calls: int
    labels: int
    probes: int
    inputs: int


class Phase(Enum):
    OPEN = 'open'
    FROZEN = 'frozen'
    SEALED = 'sealed'
    RETIRED = 'retired'


class Episode:
    """Trusted host fixes the partition, budgets, engine versions and evidence root."""
    def __init__(self, context, domain, root, training, inputs, audit, pool, targets,
                 engines, limits):
        require(token(context) and token(root), 'context or root')
        require(type(limits) is Limits and all(type(v) is int and v >= 0
                for v in vars(limits).values()), 'limits')
        require(type(engines) is dict and set(engines) in
                ({'zero', 'vincent'}, {'zero', 'vincent', 'tree'}), 'engine inventory')
        require(all(token(v) for v in engines.values()), 'versions')
        require(len(engines) <= limits.calls, 'call budget')
        require(sequence(training) and 1 <= len(training) <= 64 and
                sequence(inputs) and 2 <= len(inputs) <= min(limits.inputs, 30), 'batch size')
        require(all(sequence(p) and len(p)==2 for p in training), 'training format')
        self._train = tuple((normalize(domain, x), normalize(domain, y, answer=True))
                            for x,y in training)
        self._q = tuple(normalize(domain, x) for x in inputs)
        require(len(set(self._q + tuple(x for x,_ in self._train))) ==
                len(inputs) + len(training), 'input reuse')
        require(all(sequence(x) for x in (audit,pool,targets)) and audit and targets, 'roles')
        self._audit, self._pool, self._targets = map(tuple, (audit,pool,targets))
        roles = self._audit + self._pool + self._targets
        require(all(type(i) is int for i in roles) and sorted(roles)==list(range(len(inputs))),
                'partition')
        require(len(training)+len(audit) <= limits.labels, 'label budget')
        self._engines = dict(engines)
        self._limits, self._domain, self._root = limits, domain, root
        self._context = context
        self._phase = Phase.OPEN
        self._offers = {}
        self._events = []
        self._id = fingerprint([context, domain, root, self._train, self._q,
                                self._audit, self._pool, self._targets, engines, vars(limits)])
        self._record('opened', self._id)

    def _record(self, event, item):
        self._events.append((event, fingerprint([self._events[-1][1] if self._events else '',
                                                 event, item])))

    @property
    def phase(self):
        return self._phase

    @property
    def events(self):
        return tuple(self._events)

    def request(self):
        require(self.phase == Phase.OPEN, 'closed request')
        return dict(domain=self._domain, training=self._train, inputs=self._q)

    def ticket(self, arm):
        require(self.phase == Phase.OPEN and arm in self._engines, 'unknown or closed arm')
        return fingerprint([self._id, arm, self._engines[arm]])

    def submit(self, arm, ticket, predictions, work, cpu):
        require(ticket == self.ticket(arm) and arm not in self._offers, 'stale or duplicate')
        require(sequence(predictions) and len(predictions)==len(self._q), 'forecast length')
        require(type(work) is dict and work and all(token(k) and type(v) in (bool,int)
                and v >= 0 for k,v in work.items()), 'work')
        require(type(cpu) in (float,int) and 0 <= cpu < float('inf'), 'cpu')
        vals = tuple(None if v is None else normalize(self._domain,v,answer=True)
                     for v in predictions)
        self._offers[arm] = (vals, tuple(sorted(work.items())), cpu)

    def freeze(self, probes):
        require(self.phase == Phase.OPEN and self._offers.keys()==self._engines.keys(),
                'missing forecast or closed')
        require(sequence(probes) and all(type(i) is int and i in self._pool for i in probes)
                and len(set(probes))==len(probes), 'illegal probe')
        require(len(probes)<=self._limits.probes and
                len(self._train)+len(self._audit)+len(probes)<=self._limits.labels, 'probe budget')
        self._checks = self._audit + tuple(probes)
        self._record('frozen', [self._offers, self._checks])
        self._phase = Phase.FROZEN
        return self._events[-1][1]

    def seal(self, commitment, evidence):
        require(self.phase == Phase.FROZEN and commitment==self._events[-1][1], 'wrong commitment')
        require(type(evidence) is dict and all(type(i) is int for i in evidence)
                and set(evidence)==set(self._checks), 'unexpected or missing evidence')
        labels = {i:normalize(self._domain,evidence[i],answer=True) for i in self._checks}
        audit = {}
        for arm in sorted(self._offers):
            values = self._offers[arm][0]
            missing = [i for i in labels if values[i] is None]
            wrong = [i for i,y in labels.items() if values[i] is not None and values[i]!=y]
            audit[arm] = dict(missing=missing, wrong=wrong, passed=not (missing or wrong))
        decisions = []
        for i in self._targets:
            eligible = {k:self._offers[k][0][i] for k in ('zero','vincent')
                        if audit[k]['passed'] and self._offers[k][0][i] is not None}
            unique = set(eligible.values())
            value = next(iter(unique)) if len(unique)==1 else None
            state = ('conflict' if len(unique)>1 else 'agreement' if len(eligible)==2
                     else 'single' if eligible else 'withheld')
            decisions.append(dict(index=i, value=value, status=state, proposals=eligible,
                                  support='conditional' if value is not None else 'unresolved',
                                  origins=[self._root] if eligible else []))
        budget = dict(calls=len(self._offers), shared_labels=len(self._train)+len(labels),
                      probes=len(labels)-len(self._audit), inputs=len(self._q),
                      cpu_seconds={a:self._offers[a][2] for a in sorted(self._offers)},
                      work={a:dict(self._offers[a][1]) for a in sorted(self._offers)})
        result = dict(context=self._context, engines=dict(self._engines), audit=audit,
                      decisions=decisions, budget=budget, root=self._root)
        self._record('sealed', [labels, result])
        self._phase = Phase.SEALED
        result['events'] = self.events
        return json.loads(canonical(result))

    def retire(self, reason):
        require(self.phase != Phase.RETIRED and token(reason), 'retirement')
        self._record('retired', reason)
        self._phase = Phase.RETIRED
