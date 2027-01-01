"""Sparse hybrid reservoir with local supervised plasticity. CPU, no downloads."""
from copy import deepcopy
from math import exp, tanh
from random import Random
from .interactions import interaction

LIMIT = 4096
GROUP = 37


def validate(x):
    if len(x) != 6 or any(type(v) is not int or v not in (0, 1) for v in x):
        raise ValueError('expected six binary integers')
    return tuple(x)


class Unit:
    def __init__(self, rng, peers):
        self.encoder = [rng.uniform(-1, 1) for _ in range(6)]
        self.bias = rng.uniform(-0.5, 0.5)
        self.peers = rng.sample(peers, min(8, len(peers)))
        self.curves = [[rng.uniform(-1, 1) for _ in range(5)] for _ in self.peers]
        self.active = list(range(len(self.peers)))
        self.readout = 0.
        self.utility = [0.] * len(self.peers)
        self.error = 1.
        self.events = 0
        self.mask = None

    def encode(self, x):
        projection = sum(w * v for w, v in zip(self.encoder, x)) + self.bias
        if self.mask is not None:
            projection = 1.25 * interaction(x, self.mask) + .18 * projection
        drive = tanh(projection)
        # Two leaky integration ticks with a subtractive reset.
        voltage = 0.
        count = 0
        for _ in range(2):
            voltage = 0.65 * voltage + drive
            if voltage >= 0.8:
                voltage -= 0.8
                count += 1
        return drive, voltage, count

    def forward(self, signals, learn):
        query, residual, spikes = signals[self.index]
        context = normalizer = 0.
        trace = []
        for e in self.active:
            key, _, event = signals[self.peers[e]]
            weight = exp(2 * query * key)
            pos = 2 * (key + 1)
            left = min(3, int(pos))
            t = pos - left
            curve = self.curves[e]
            value = curve[left] * (1 - t) + curve[left + 1] * t
            if event:
                value += 0.35 * event
            context += weight * value
            normalizer += weight
            if learn:
                trace.append((e, left, t, weight, value))
        # Scalar SiLU gate times the contextual value branch.
        gate = query / (1 + exp(-query))
        h = tanh(query + 0.25 * residual + 0.3 * spikes + gate * context / normalizer)
        return h, (trace, gate / normalizer, spikes)

    def update(self, delta, h, tape):
        trace, scale, spikes = tape
        self.events += spikes
        self.error = 0.9 * self.error + 0.1 * abs(delta)
        gradient = delta * self.readout * (1 - h*h) * scale
        for e, left, t, weight, value in trace:
            step = 0.08 * gradient * weight
            self.curves[e][left] += step * (1 - t)
            self.curves[e][left + 1] += step * t
            self.utility[e] += abs(weight * value * scale)
        self.readout += 0.35 * delta * h


class Network:
    population_limit = LIMIT

    def __init__(self, size=999, seed=31, *, interactions=False, numeric=False):
        self.numeric = numeric
        self.interactions = interactions
        if type(size) is not int or not 2 <= size <= self.population_limit:
            raise ValueError(f'population outside [2,{self.population_limit}]')
        self.units = []
        self.seed = seed
        self.births = 0
        self.bias = 0.
        self.steps = 0
        self.groups = []
        self._grow(size)

    def _grow(self, count):
        if count < 2 or count + len(self.units) > self.population_limit:
            raise ValueError('growth exceeds budget or group too small')
        while count:
            n = min(GROUP, count)
            if count - n == 1:
                n -= 1
            start = len(self.units)
            group = list(range(start, start+n))
            self.groups.append(group)
            for i in group:
                u = Unit(Random(self.seed * 10000 + self.births), [j for j in group if j != i])
                u.index = i
                if self.interactions:
                    u.mask = 1 + (self.births*37 + self.seed) % 63
                self.births += 1
                self.units.append(u)
            count -= n

    def vector(self, x):
        if self.numeric:
            if len(x)!=6 or any(type(v) is not int or abs(v)>6 for v in x):
                raise ValueError('expected six integers in [-6,6]')
            return tuple(v/6 for v in x)
        return tuple(2*v-1 for v in validate(x))

    def features(self, x):
        signed = self.vector(x)
        signals = [u.encode(signed) for u in self.units]
        return [u.forward(signals, False)[0] for u in self.units]

    def step(self, x, label=None):
        return self._step(x, label, None)

    def _step(self, x, label, cache):
        x = self.vector(x)
        learning = label is not None
        if learning and (type(label) is not int or label not in (0, 1)):
            raise ValueError('invalid label')
        if cache is not None and x in cache:
            signals = cache[x]
        else:
            signals = [u.encode(x) for u in self.units]
            if cache is not None:
                cache[x] = signals
        outputs = [u.forward(signals, learning) for u in self.units]
        norm = len(outputs)
        score = self.bias + sum(u.readout * h for u, (h, _) in zip(self.units, outputs)) / norm
        if learning:
            delta = max(-2., min(2., 2*label-1-score))
            for u, (h, tape) in zip(self.units, outputs):
                u.update(delta, h, tape)
            self.bias += 0.08 * delta
            self.steps += 1
        return max(0., min(1., (1 + score)/2))

    def fit(self, rows, epochs=3, *, reuse=True):
        # Fixed encoders, immutable signals. Cache lifetime cannot cross mutations.
        cache = {} if reuse and epochs > 1 else None
        for _ in range(epochs):
            for x, y in rows:
                self._step(x, y, cache)

    def batch(self, xs):
        # Macro scheduling: exact coalescing within a frozen prediction batch.
        cache = {}
        scores = []
        for x in xs:
            key = tuple(x) if self.numeric else validate(x)
            if key not in cache:
                cache[key] = self.step(key)
            scores.append(cache[key])
        return scores, len(xs)-len(cache)

    def _micro(self):
        for u in self.units:
            ranked = sorted(range(len(u.peers)), key=u.utility.__getitem__, reverse=True)
            total = sum(u.utility)
            kept = 0.
            u.active = []
            for e in ranked:
                kept += u.utility[e]
                u.active.append(e)
                if kept >= 0.80 * total:
                    break

    def _prune(self):
        # Remove the weakest group. Each group has private adjacency.
        weakest = min(self.groups, key=lambda g: sum(abs(self.units[i].readout)
                      for i in g)/len(g))
        self.groups.remove(weakest)
        order = [i for group in self.groups for i in group]
        remap = {i:j for j,i in enumerate(order)}
        self.units = [self.units[i] for i in order]
        for i, u in enumerate(self.units):
            u.index = i
            u.peers = [remap[j] for j in u.peers]
        self.groups = [[remap[i] for i in g] for g in self.groups]

    def cost(self):
        return len(self.units) + sum(len(u.active) for u in self.units)

    def optimize(self, train, validation):
        """One bounded search. Selection uses training-internal validation only."""
        if not train or not validation or {tuple(x) for x,y in train} & {
                tuple(x) for x,y in validation}:
            raise ValueError('need disjoint fitting and validation data')

        def metrics(net):
            scores, _ = net.batch([x for x,y in validation])
            errors = [p-y for p, (_, y) in zip(scores, validation)]
            wrong = sum((p >= .5) != y for p, (_, y) in zip(scores, validation))
            return dict(wrong=wrong, mse=sum(e*e for e in errors)/len(errors),
                        cost=net.cost(), size=len(net.units))

        history = []
        best = metrics(self)
        for action in ('edges', 'prune', 'grow'):
            if action == 'prune' and len(self.groups) == 1:
                continue
            remaining = self.population_limit - len(self.units)
            if action == 'grow' and remaining < 2:
                continue
            trial = deepcopy(self)
            if action == 'edges':
                trial._micro()
            elif action == 'prune':
                trial._prune()
            else:
                trial._grow(min(GROUP, remaining))
                # Compare against equal extra training for an unchanged network.
                control = deepcopy(self)
                control.fit(train, 1)
                trial.fit(train, 1)
                reference = metrics(control)
                if reference['wrong'] <= best['wrong'] and reference['mse'] < best['mse']:
                    self.__dict__.update(control.__dict__)
                    best = reference
            after = metrics(trial)
            accepted = (after['wrong'] <= best['wrong'] and
                        ((after['cost'] < best['cost'] and after['mse'] <= best['mse'])
                         or (action == 'grow' and after['mse'] < best['mse'] - .001
                             and after['mse'] < reference['mse'] and
                             after['wrong'] <= reference['wrong'])))
            history.append(dict(action=action, before=best, trial=after, accepted=accepted,
                                **({'control': reference} if action == 'grow' else {})))
            if accepted:
                self.__dict__.update(trial.__dict__)
                best = after
        return history
