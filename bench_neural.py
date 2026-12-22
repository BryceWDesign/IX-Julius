"""Reproduce a paired synthetic screen. No answers in training or tuning."""
import json
from random import Random
from time import perf_counter
from itertools import product
from julius.neural import Network
from study24 import world


def case(seed, family):
    rows, targets, label = world(seed, family)
    extra = [x for x in product((0,1), repeat=6) if x not in dict(rows) and x not in targets]
    Random(seed+1).shuffle(extra)
    train = rows + [(x,label(x)) for x in extra[:12]]
    valid = [(x,label(x)) for x in extra[12:20]]
    return train, valid, targets, label


def screen():
    for seed in range(912330,912334):
        for family in ('majority','switch','xor','table'):
            train, valid, xs, truth = case(seed,family)
            for size in (0,32,256,999):
                start = perf_counter()
                if not size:
                    def nearest(x):
                        ordered = sorted(train, key=lambda r:sum(a!=b for a,b in zip(r[0],x)))
                        return sum(y for _,y in ordered[:3])/3
                    scores = [nearest(x) for x in xs]
                else:
                    net = Network(size)
                    net.fit(train)
                    scores, _ = net.batch(xs)
                elapsed = perf_counter()-start
                def correct(ps):
                    return sum((p>=.5)==truth(x) for x,p in zip(xs,ps))
                yield dict(seed=seed, family=family, size=size, correct=correct(scores), seconds=elapsed)
                if size == 999:
                    start = perf_counter()
                    trace = net.optimize(train, valid)
                    scores, _ = net.batch(xs)
                    yield dict(seed=seed, family=family, size='auto', final=len(net.units),
                               correct=correct(scores), trace=trace,
                               seconds=elapsed+perf_counter()-start)


if __name__ == '__main__':
    for row in screen():
        print(json.dumps(row), flush=True)
