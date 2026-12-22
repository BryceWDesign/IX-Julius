"""Supervised spline adaptation with an identical ridge readout for both arms."""
from math import sqrt, isfinite
from .neural import Network


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def solve(matrix, rhs):
    """Solve a positive definite ridge system by Cholesky factorization."""
    lower = []
    for i,row in enumerate(matrix):
        current = []
        for j in range(i):
            current.append((row[j]-dot(current,lower[j][:j]))/lower[j][j])
        diagonal = row[i]-dot(current,current)
        if diagonal<=0 or not isfinite(diagonal):
            raise ValueError('invalid ridge system')
        current.append(sqrt(diagonal))
        lower.append(current)
    y = []
    for row,b in zip(lower,rhs,strict=True):
        y.append((b-dot(row[:-1],y))/row[-1])
    answer = [0.]*len(y)
    for i in reversed(range(len(y))):
        answer[i] = (y[i]-sum(lower[j][i]*answer[j] for j in range(i+1,len(y))))/lower[i][i]
    return answer


class Ridge:
    """Centered features and labels. Regularization scales with total feature variance."""
    def __init__(self, rows, labels):
        n = len(rows)
        if not n or n!=len(labels) or not rows[0]:
            raise ValueError('invalid rows')
        self.center = [sum(col)/n for col in zip(*rows,strict=True)]
        self.bias = sum(labels)/n
        xs = [self.centered(x) for x in rows]
        gram = [[0.]*n for _ in rows]
        for i,x in enumerate(xs):
            for j in range(i+1):
                gram[i][j] = gram[j][i] = dot(x,xs[j])
        penalty = max(1e-8,.08*sum(gram[i][i] for i in range(n))/n)
        for i in range(n):
            gram[i][i] += penalty
        alpha = solve(gram,[v-self.bias for v in labels])
        self.weights = [dot(col,alpha) for col in zip(*xs)]

    def centered(self,x):
        return [a-b for a,b in zip(x,self.center,strict=True)]

    def score(self,x):
        return self.bias+dot(self.centered(x),self.weights)


def jacobian(h,tape):
    """Derivative of the unit activation with respect to each active spline knot."""
    trace,scale,_ = tape
    factor = (1-h*h)*scale
    for e,left,t,weight,_ in trace:
        d = weight*factor
        yield e,left,d*(1-t),d*t


def adjust(net, signals, readout, target):
    outputs = [u.forward(signals,True) for u in net.units]
    error = target-readout.score([h for h,_ in outputs])
    gradients = []
    norm = 0.
    for w,(h,tape) in zip(readout.weights,outputs,strict=True):
        partial = list(jacobian(h,tape))
        gradients.append(partial)
        norm += w*w*sum(a*a+b*b for _,_,a,b in partial)
    if norm<1e-12:
        return
    step = .35*max(-1.,min(1.,error))/norm
    for u,w,partial in zip(net.units,readout.weights,gradients,strict=True):
        for e,left,a,b in partial:
            curve = u.curves[e]
            for j,d in ((left,a),(left+1,b)):
                curve[j] = min(3.,max(-3.,curve[j]+step*w*d))


class Plastic:
    def __init__(self, rows, size=999, seed=31, train=True):
        if not 1<=len(rows)<=80:
            raise ValueError('one to eighty labels required')
        self.net = Network(size,seed=seed,numeric=True)
        examples = []
        labels = []
        for x,y in rows:
            if type(y) is not int or y not in (0,1):
                raise ValueError('binary labels required')
            v = self.net.vector(x)
            examples.append([u.encode(v) for u in self.net.units])
            labels.append(2*y-1)
        def fit():
            features = [[u.forward(s,False)[0] for u in self.net.units] for s in examples]
            return Ridge(features,labels)
        self.head = fit()
        # Only the spline coefficients change. Attention, encoders and events
        # are independent of those coefficients, so cached signals stay exact.
        if train:
            for s,y in zip(examples,labels,strict=True):
                adjust(self.net,s,self.head,y)
            self.head = fit()

    def score(self,x):
        return self.head.score(self.net.features(x))
