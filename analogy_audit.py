"""Independent data generation and paired evaluation. No held-out labels go to solve()."""
import argparse
import json
from itertools import permutations, product
from random import Random

from julius.analogy import learn, receive

PAIRS = tuple(permutations(('bits', 'numbers', 'grids'), 2))
FAMILIES = ('local', 'count', 'grouped', 'unrelated', 'noise', 'late_exception')


def render(domain, x, style, rng):
    if domain == 'bits':
        return x
    # Order a walk so successive differences have the requested signs.
    walk = [0.]
    for bit in x:
        walk.append(walk[-1] + (1 if bit else -1)*rng.uniform(1, 2))
    ranks = [sorted(walk).index(v) for v in walk]
    if domain == 'numbers':
        if style:
            return tuple(v*rng.choice([-1, 1]) for v in ranks)
        return tuple(v-3 for v in ranks)
    lines = []
    for n in ranks:
        if style & 1:
            colors = rng.sample(range(1, 10), n)
            row = colors + [rng.choice(colors) if colors else 0 for _ in range(8-n)]
        else:
            row = [rng.randrange(1, 10) for _ in range(n)] + [0]*(8-n)
        rng.shuffle(row)
        lines.append(tuple(row))
    return tuple(zip(*lines)) if style & 2 else tuple(lines)


def rule(rng, family):
    axes = rng.sample(range(6), 6)
    if family == 'count':
        table = rng.choice(((0, 0, 1, 1, 1), (0, 1, 0, 1, 0), (0, 1, 1, 0, 0)))
        return lambda x: table[sum(x[i] for i in axes[:4])]
    if family == 'grouped':
        table = rng.sample([0, 1]*8, 16)
        return lambda x: table[4*sum(x[i] for i in axes[:3])+sum(x[i] for i in axes[3:])]
    table = rng.choice(((0, 0, 0, 1, 0, 1, 1, 1), (0, 1, 1, 0, 1, 0, 0, 1),
                        (0, 0, 1, 1, 0, 1, 0, 1)))
    return lambda x: table[4*x[axes[0]]+2*x[axes[1]]+x[axes[2]]]


def case(seed, family, source, dest):
    rng = Random(seed)
    f = rule(rng, family)
    # A nonconstant function of four essential inputs cannot be a permutation
    # or complement of these three-essential-input donor rules.
    other = rule(rng, 'count')
    points = rng.sample(list(product((0, 1), repeat=6)), 64)
    order = list(range(6))
    offset = rng.randrange(1, 6)
    order = order[offset:]+order[:offset]
    if rng.randrange(2):
        order.reverse()
    flip = rng.randrange(2)
    if seed % 4 == 0:
        order, flip = list(range(6)), 0
    a, b = rng.randrange(4), rng.randrange(4)
    donor = [(render(source, x, a, rng), f(x)) for x in points[:28]]
    receiver = []
    for j, x in enumerate(points[28:]):
        z = tuple((x[i]+flip) % 2 for i in order)
        y = f(x)
        if family == 'unrelated':
            y = other(x)
        elif family == 'noise':
            y = rng.randrange(2)
        elif family == 'late_exception' and j >= 14:
            y = 1-y
        receiver.append((render(dest, z, b, rng), y))
    assert len(set(x for x, _ in receiver)) == 36
    support, check, test = receiver[:9], receiver[9:14], receiver[14:]
    return dict(donor=dict(domain=source, rows=donor),
                receiver=dict(domain=dest, support=support, check=check,
                              inputs=[x for x, _ in test])), [y for _, y in test]


def score(predictions, labels):
    correct = sum(p == y for p, y in zip(predictions, labels, strict=True))
    held = predictions.count(None)
    return dict(correct=correct, wrong=len(labels)-held-correct, held=held, predictions=predictions)


def trial(seed, family, source, dest):
    spec, labels = case(seed, family, source, dest)
    bank = learn(**spec['donor'])
    req = spec['receiver']
    result = receive(bank, **req)
    direct = receive(bank, **req, mappings=((0, 1, 0),))
    assert result['local'] == direct['local']
    return dict(seed=seed, family=family, source=source, dest=dest, identity=seed%4 == 0,
                status=result['reason'], mappings=result['alignments'],
                check_predictions=result['check_predictions'], truth=labels,
                scores={k: score(p, labels) for k, p in (
                    ('receiver', result['local']), ('fixed', direct['transferred']),
                    ('aligned', result['transferred']), ('combined', result['answers']))})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start', type=int, default=43100)
    parser.add_argument('--count', type=int, default=40)
    args = parser.parse_args()
    for family in FAMILIES:
        for source, dest in PAIRS:
            for seed in range(args.start, args.start+args.count):
                print(json.dumps(trial(seed, family, source, dest), sort_keys=True))
