"""Bounded source-specific representation search for numeric classification."""
from itertools import product
from .neural import Network, Unit
from .specialization import sparse_batch


def transform(x, kind):
    if kind == 'absolute':
        return tuple(abs(v) for v in x)
    if kind == 'square':
        return tuple(v*v for v in x)
    return x


def dot(x, w):
    return sum(a*b for a,b in zip(x,w,strict=True))


def candidates():
    for kind in ('linear','absolute','square'):
        for w in product((-1,0,1), repeat=6):
            if any(w):
                yield kind,w,None,None


def refine(previous, rows):
    """All thresholds low < t <= high remain feasible for a positive score >= t."""
    features = {kind:[(transform(x,kind),y) for x,y in rows]
                for kind in ('linear','absolute','square')}
    for kind,w,low,high in previous:
        for x,y in features[kind]:
            value = dot(x,w)
            if y:
                high = value if high is None else min(high,value)
            else:
                low = value if low is None else max(low,value)
            if low is not None and high is not None and low >= high:
                break
        else:
            yield kind,w,low,high


def consensus(rules, x):
    vote = None
    for kind,w,low,high in rules:
        z = dot(transform(x,kind),w)
        if low is not None and z <= low:
            y = 0
        elif high is not None and z >= high:
            y = 1
        else:
            return None
        if vote is not None and vote != y:
            return None
        vote = y
    return vote


class LearnedUnit(Unit):
    def __init__(self, base, rule):
        # Read-only overlay shares its learned spline curves and neighbors.
        self.__dict__.update(vars(base))
        self.kind, weights, low, high = rule
        self.encoder = [2*w/(high-low) for w in weights]
        self.bias = -(high+low)/(high-low)
        self.mask = None

    def encode(self, x):
        raw = tuple(round(v*6) for v in x)
        return super().encode(transform(raw,self.kind))


class Head:
    def __init__(self, net, rules):
        self.width = len(net.units)
        selected = sorted(rules,key=lambda rule:sum(map(abs,rule[1])))[:min(12,self.width)]
        self.units = {i*self.width//len(selected):LearnedUnit(
            net.units[i*self.width//len(selected)],rule) for i,rule in enumerate(selected)}
        self.weights = {i:1/len(selected) for i in self.units}


class Memory:
    def __init__(self, source, size=999):
        if not isinstance(source,str) or not source.strip() or len(source)>128:
            raise ValueError('explicit source revision required')
        self.source = source
        self.net = Network(size,numeric=True)
        self.rules = list(candidates())
        self.seen = {}
        self.stages = []

    def observe(self, rows):
        if len(rows)!=10:
            raise ValueError('ten training rows required')
        train = {}
        for x,y in rows:
            self.net.vector(x)
            x = tuple(x)
            if type(y) is not int or y not in (0,1) or x in train:
                raise ValueError('invalid training batch')
            if x in self.seen and self.seen[x]!=y:
                raise ValueError('label changed under same source')
            train[x] = y
        novel = [(x,y) for x,y in train.items() if x not in self.seen]
        if not novel:
            return
        if len(self.stages)>=8:
            raise ValueError('history capacity reached')
        remaining = list(refine(self.rules, novel))
        if not remaining:
            raise ValueError('no compatible representation; source change or unsupported law')
        self.net.fit(novel)
        self.rules = remaining
        self.seen.update(novel)
        self.stages.append(list(train.items()))

    def predict(self, xs):
        for x in xs:
            self.net.vector(x)
        if len(set(self.seen.values()))!=2:
            return [None]*len(xs), [None]*len(xs), {}
        head = Head(self.net,self.rules)
        scores,plan = sparse_batch(self.net,head,xs,overrides=head.units)
        simple = [consensus(self.rules,x) for x in xs]
        hybrid = [v if abs(p-.5)>=.10 and int(p>=.5)==v else None
                  for v,p in zip(simple,scores,strict=True)]
        return hybrid,simple,plan
