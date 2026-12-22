"""Learn a pair of discrete one-dimensional response curves from training labels."""
from itertools import combinations
from math import tanh
from random import Random

from .continual import Memory, refine, consensus
from .neural import Unit
from .specialization import sparse_batch


def graph_fit(edges):
    """Exact sign constraints, independent of numerical optimization."""
    adjacent = {}
    for a,b,y in edges:
        adjacent.setdefault(a, []).append((b,y))
        adjacent.setdefault(b, []).append((a,y))
    signs = {}
    for root in adjacent:
        if root in signs:
            continue
        signs[root] = (root,1)
        queue = [root]
        while queue:
            i = queue.pop()
            for j,y in adjacent[i]:
                desired = (root,signs[i][1]*y)
                if j not in signs:
                    signs[j] = desired
                    queue.append(j)
                elif signs[j] != desired:
                    return None
    return signs


def learn(edges, seed):
    """Local two-factor updates minimize signed reconstruction error."""
    rng = Random(seed)
    values = [rng.uniform(-.2,.2) for _ in range(26)]
    rows = list(edges)
    for epoch in range(80):
        rng.shuffle(rows)
        rate = .19/(1+epoch/50)
        for a,b,y in rows:
            u,v = values[a],values[b]
            delta = y-u*v
            values[a] = max(-1.5,min(1.5,u+rate*(delta*v-.005*u)))
            values[b] = max(-1.5,min(1.5,v+rate*(delta*u-.005*v)))
        if all(y*values[a]*values[b]>.65 for a,b,y in rows):
            return values
    return None


class FactorUnit(Unit):
    def __init__(self, base, pair, values):
        self.__dict__.update(vars(base))
        self.pair = pair
        self.values = values
        self.mask = None
        self.encoder = [1.,0.,0.,0.,0.,0.]
        self.bias = 0.

    def encode(self, x):
        i,j = self.pair
        u = self.values[round(6*x[i])+6]
        v = self.values[round(6*x[j])+19]
        return super().encode((1.5*tanh(2*u)*tanh(2*v),0,0,0,0,0))


class PairHead:
    def __init__(self, net, train):
        self.width = len(net.units)
        self.units = {}
        self.weights = {}
        self.graphs = {}
        self.fitted = {}
        for i,j in combinations(range(6),2):
            edges = [(x[i]+6,x[j]+19,2*y-1) for x,y in train.items()]
            graph = graph_fit(edges)
            if graph is not None:
                self.graphs[i,j] = graph
            # Numerical learner never consults the graph or its answers.
            curves = []
            for seed in range(4):
                values = learn(edges,seed)
                if values is not None:
                    curves.append(values)
                if len(curves)==2:
                    break
            if len(curves)==2:
                self.fitted[i,j] = curves
        if len(self.fitted)==1 and self.width>=2:
            pair,curves = next(iter(self.fitted.items()))
            for index,curve in zip((0,self.width//2),curves):
                self.units[index] = FactorUnit(net.units[index],pair,curve)
                self.weights[index] = .5

    def symbolic(self,x):
        answers = set()
        for (i,j),graph in self.graphs.items():
            a,b = graph.get(x[i]+6),graph.get(x[j]+19)
            if a is None or b is None or a[0]!=b[0]:
                return None
            answers.add(int(a[1]==b[1]))
        return answers.pop() if len(answers)==1 else None

    def predict(self, net, xs):
        if not self.units:
            return [None]*len(xs),[None]*len(xs)
        scores,_ = sparse_batch(net,self,xs,overrides=self.units)
        (i,j),curves = next(iter(self.fitted.items()))
        raw = []
        for x in xs:
            products = [v[x[i]+6]*v[x[j]+19] for v in curves]
            raw.append(1 if min(products)>.4 else 0 if max(products)<-.4 else None)
        return [v if abs(s-.5)>=.1 and int(s>=.5)==v else None
                for s,v in zip(scores,raw,strict=True)],raw


class Discovery(Memory):
    """Preserve the previous threshold family as an independently scored control."""
    def observe(self, rows):
        if len(rows)!=10:
            raise ValueError('ten training rows required')
        train = {}
        for x,y in rows:
            self.net.vector(x)
            x = tuple(x)
            if type(y) is not int or y not in (0,1) or x in train:
                raise ValueError('bad training row')
            if x in self.seen and self.seen[x]!=y:
                raise ValueError('source changed')
            train[x]=y
        novel = [(x,y) for x,y in train.items() if x not in self.seen]
        if not novel:
            return
        if len(self.stages)>=8:
            raise ValueError('history capacity reached')
        remaining = list(refine(self.rules,novel))
        merged = {**self.seen,**train}
        # Reject before mutating. This guard tests representability only.
        if not remaining and not any(graph_fit([(x[i]+6,x[j]+19,2*y-1)
                for x,y in merged.items()]) is not None for i,j in combinations(range(6),2)):
            raise ValueError('no supported representation')
        self.net.fit(novel)
        self.rules = remaining
        self.seen = merged
        self.stages.append(list(train.items()))

    def proposals(self,xs):
        for x in xs:
            self.net.vector(x)
        head = PairHead(self.net,self.seen)
        neural,raw = head.predict(self.net,xs)
        graph = [head.symbolic(x) for x in xs]
        prior = [consensus(self.rules,x) for x in xs]
        if len(self.seen)<20 or len(set(self.seen.values()))!=2:
            neural,raw,graph = [[None]*len(xs) for _ in range(3)]
        return dict(neural=neural,raw=raw,graph=graph,threshold=prior),head
