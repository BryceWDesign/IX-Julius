"""Sparse readout for six-bit interaction features."""
from math import prod


def interaction(signed, mask):
    return prod(v for j, v in enumerate(signed) if mask & (1 << j))


def basis(x):
    signed = [2*v-1 for v in x]
    return [interaction(signed, mask) for mask in range(1, 64)]


class Readout:
    """Greedy coordinate descent with a bias and bounded work."""
    def __init__(self, rows, labels):
        cols = list(zip(*rows, strict=True)) + [(1.,)*len(rows)]
        norms = [sum(v*v for v in col) for col in cols]
        residual = [2*y-1 for y in labels]
        if len(rows) != len(labels) or not rows:
            raise ValueError('need nonempty labeled rows')
        self.weights = {}
        for _ in range(min(16, len(rows)//2)):
            dots = [sum(v*r for v,r in zip(col, residual)) for col in cols]
            j = max(range(len(cols)), key=lambda i: dots[i]**2 / max(norms[i], 1e-12))
            if norms[j] < 1e-12 or abs(dots[j]) < 1e-9:
                break
            step = dots[j] / norms[j]
            self.weights[j] = self.weights.get(j, 0.) + step
            residual = [r-step*v for r,v in zip(residual, cols[j])]
            if max(map(abs, residual)) < .4:
                break
        self.width = len(cols)-1
        self.consistent = max(map(abs, residual)) < .75

    def score(self, row):
        if len(row) != self.width:
            raise ValueError('feature width changed')
        z = sum(w*(1. if j == self.width else row[j]) for j,w in self.weights.items())
        return min(1., max(0., .5 + .5*z))
