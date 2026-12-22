"""Train-only projection discovery and dependency-aware execution."""
from copy import copy
from math import exp
from random import Random


def projection(rows, seed):
    """Learn a separating projection by regularized logistic gradient descent."""
    rng = Random(seed)
    weights = [rng.uniform(-.02,.02) for _ in range(7)]
    for epoch in range(80):
        rng.shuffle(rows)
        rate = .4/(1+epoch/40)
        for x,y in rows:
            margin = y*sum(a*b for a,b in zip(x,weights,strict=True))
            step = rate*y/(1+exp(min(60.,margin)))
            for j, value in enumerate(x):
                weights[j] += step*value - .001*rate*weights[j]
    return weights


def sparse_batch(net, readout, xs, *, compact=True, overrides=None):
    """Only peer encoders, not their downstream activations, feed selected units."""
    overrides = overrides or {}
    width = len(net.units)
    if width != readout.width:
        raise ValueError('readout width does not match network')
    selected = {i for i in readout.weights if i != width} if compact else set(range(width))
    groups = [g for g in net.groups if selected.intersection(g)]
    outputs = [i for g in groups for i in g if i in selected]
    units = {i:overrides.get(i,net.units[i]) for i in outputs}
    needed = selected | {u.peers[e] for u in units.values() for e in u.active}
    encoders = {i:overrides.get(i,net.units[i]) for i in needed}
    cache = {}
    scores = []
    for x in xs:
        key = tuple(x)
        if not compact or key not in cache:
            vector = net.vector(key)
            signals = {i:u.encode(vector) for i,u in encoders.items()}
            activations = {i:u.forward(signals,False)[0] for i,u in units.items()}
            z = sum(w*(1. if i == width else activations[i]) for i,w in readout.weights.items())
            if overrides and any((activations[i] if z>=0 else -activations[i]) < .20
                                 for i in readout.weights):
                cache[key] = .5
            else:
                cache[key] = min(1., max(0., .5+.5*z))
        scores.append(cache[key])
    return scores, dict(groups=len(groups), encoders=len(needed), outputs=len(outputs),
                        batch_hits=len(xs)-len(cache) if compact else 0)


class Specialists:
    """Temporary per-task encoder overrides. Base weights remain available for rollback."""
    def __init__(self, net, train):
        self.width = len(net.units)
        self.units = {}
        self.weights = {}
        self.consistent = False
        if len(train)<10 or len(set(train.values()))!=2 or self.width<5:
            return
        rows = [(net.vector(x)+(1.,), 2*y-1) for x,y in sorted(train.items())]
        for j in range(5):
            index = j*self.width//5
            fit = rows if not j else [r for k,r in enumerate(rows) if k%4!=j-1]
            w = projection(list(fit), j)
            u = copy(net.units[index])
            u.encoder, u.bias, u.mask = w[:-1], w[-1], None
            self.units[index] = u
            self.weights[index] = .2
        # Admission uses only training inputs, including held-out folds.
        estimates, _ = sparse_batch(net,self,list(train),overrides=self.units)
        self.consistent = (sum(p==.5 for p in estimates) <= len(train)//4 and
                           all(p==.5 or (p>=.5)==y
                               for p,y in zip(estimates,train.values(),strict=True)) and
                           all(y*sum(v*a for v,a in zip(x,self.units[0].encoder+[self.units[0].bias])) > 0
                               for x,y in rows))
