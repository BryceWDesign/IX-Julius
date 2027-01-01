"""Bounded native hybrid reservoir recruitment; fitting never sees check labels."""
from dataclasses import dataclass
from math import isfinite
from .core import fingerprint, require
from .neural import Network
from .interactions import Readout
from .specialization import sparse_batch

CAPACITY = 22_000
DEFAULT_GROUPS = 8
MAX_GROUPS = 32
STRATEGIES = ('recruit', 'fixed', 'full')


class Population(Network):
    """Explicit larger bank; original Network retains its original cap."""
    population_limit = CAPACITY

    def __init__(self, size=CAPACITY, *, numeric=False):
        super().__init__(size, interactions=True, numeric=numeric)


@dataclass(frozen=True)
class Head:
    width: int
    # Immutable global neuron indices (width denotes the bias).
    entries: tuple
    consistent: bool

    @property
    def weights(self):
        return dict(self.entries)


def settings(size, groups, strategy):
    require(type(size) is int and 2 <= size <= CAPACITY, 'population size')
    require(type(groups) is int and 1 <= groups <= MAX_GROUPS, 'recruitment group budget')
    require(type(strategy) is str and strategy in STRATEGIES, 'recruitment strategy')


def checked_training(net, rows):
    require(type(rows) in (tuple, list) and 1 <= len(rows) <= 40, 'training size')
    train = []
    for row in rows:
        require(type(row) in (tuple, list) and len(row) == 2, 'training pair')
        x, y = row
        require(type(x) in (tuple, list), 'input vector')
        net.vector(x)
        require(type(y) is int and y in (0, 1), 'binary label')
        train.append((tuple(x), y))
    require(len({x for x, _ in train}) == len(train), 'duplicate training input')
    return train


def group_features(net, x, group_ids):
    """Calculate exact features of selected groups, including all their peer encoders."""
    vector = net.vector(x)
    ids = [i for g in group_ids for i in net.groups[g]]
    signals = {i: net.units[i].encode(vector) for i in ids}
    return [net.units[i].forward(signals, False)[0] for i in ids]


def screen(net, train, group_ids):
    return [group_features(net, x, group_ids) for x, _ in train]


def recruit(net, rows, labels, budget):
    """Greedy complementary group selection using only centered training residuals.

    Each round selects the group of the single unused-group unit with the largest
    squared residual reduction for a one-coordinate least-squares update.
    All columns of the winning group are subsequently eligible for final fit.
    The screening residual is a heuristic, not the final fitted head.
    """
    centered = []
    norms = []
    for col in zip(*rows, strict=True):
        mean = sum(col)/len(col)
        c = tuple(v-mean for v in col)
        centered.append(c)
        norms.append(sum(v*v for v in c))
    mean = sum(labels)/len(labels)
    residual = [2*(y-mean) for y in labels]
    initial = sum(v*v for v in residual)
    available = set(range(len(net.groups)))
    selected = []
    history = []
    evaluations = 0
    for _ in range(min(budget, len(net.groups))):
        best = None
        for g in sorted(available):
            for j in net.groups[g]:
                if norms[j] <= 1e-12:
                    continue
                dot = sum(v*r for v, r in zip(centered[j], residual, strict=True))
                gain = dot*dot/norms[j]
                evaluations += 1
                if best is None or gain > best[0]:
                    best = gain, g, j, dot
        if best is None or best[0] <= 1e-12:
            break
        gain, g, j, dot = best
        before = sum(v*v for v in residual)
        residual = [r-dot/norms[j]*v for r,v in zip(residual,centered[j],strict=True)]
        after = sum(v*v for v in residual)
        history.append(dict(group=g, neuron=j, estimated_reduction=gain,
                            residual_before=before, residual_after=after))
        selected.append(g)
        available.remove(g)
    return selected, history, evaluations, initial


def learn(net, rows, groups=DEFAULT_GROUPS, strategy='recruit'):
    """Fit a task-local sparse readout. No pool, audit or target argument exists."""
    settings(len(net.units), groups, strategy)
    train = checked_training(net, rows)
    labels = [y for _, y in train]
    total = len(net.groups)
    budget = min(total, groups)
    group_ids = list(range(total))
    if strategy == 'fixed':
        # Evenly spread groups across the bank; deterministic label-free control.
        group_ids = [i*total//budget for i in range(budget)]
    matrix = screen(net, train, group_ids)
    scanned = [i for g in group_ids for i in net.groups[g]]
    selection = []
    evaluations = 0
    initial = None
    if strategy == 'recruit':
        chosen, selection, evaluations, initial = recruit(net, matrix, labels, budget)
        selected = sorted(chosen)
        indices = [j for g in selected for j in net.groups[g]]
        matrix = [[row[j] for j in indices] for row in matrix]
    else:
        selected = group_ids
        indices = scanned
    local = Readout(matrix, labels)
    head = Head(len(net.units), tuple((len(net.units) if j == local.width else indices[j], w)
                                      for j,w in local.weights.items()), local.consistent)
    require(all(isfinite(w) for _,w in head.entries), 'nonfinite model')
    info = dict(strategy=strategy, domain='numbers' if net.numeric else 'bits', seed=net.seed,
                population=len(net.units), groups=total,
                group_budget=None if strategy == 'full' else groups,
                screened_groups=len(group_ids), screened_units=len(scanned),
                screened_unit_examples=len(scanned)*len(train),
                recruited_groups=selected, fitting_units=len(indices),
                selection=selection, screening_initial_residual=initial,
                screening_dot_products=evaluations, training_rows=len(train),
                training_anchor=fingerprint(train), learned_weights=[[j,w] for j,w in head.entries],
                training_consistent=head.consistent, topology_edges=net.cost()-len(net.units))
    info['model_anchor'] = fingerprint(info)
    return head, info


def predict(net, head, xs):
    return sparse_batch(net, head, xs)
