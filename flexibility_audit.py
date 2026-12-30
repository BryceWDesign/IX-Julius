"""Paired streams. Only training pairs and prior weights reach the learner."""
import argparse
import json
from random import Random

from julius.curiosity import DOMAIN
from julius.flexibility import BASE, GATE, INDEX, NAMES, episode, infer, adapt
from julius.exploration import fit, forecasts

REGIMES = ('repeat', 'change', 'shuffled', 'native', 'count', 'unseen', 'noise')


def stream(seed, regime):
    """Twelve distinct rules. Reuse input splits across conditions."""
    rng = Random(seed)
    groups = [(0, i, j) for i in range(1, 6) for j in range(i+1, 6)]
    rng.shuffle(groups)
    for step in range(12):
        split = Random(seed*1000+step).sample(DOMAIN, 64)
        group = groups[0] if regime == 'repeat' or (regime == 'change' and step < 6) else groups[1]
        if regime == 'shuffled':
            group = rng.choice(groups)
        axes = rng.sample(range(6), 6)
        table = [rng.randrange(2) for _ in range(16)]
        def label(x):
            if regime == 'noise':
                return rng.randrange(2)
            if regime == 'native':
                return table[4*x[axes[0]] + 2*x[axes[1]] + x[axes[2]]]
            if regime == 'count':
                return table[sum(x[i] for i in axes[:4+step%3])]
            if regime == 'unseen':
                # Weighted comparison with a signed coordinate, outside the training generator.
                return int(3*x[axes[0]] + 2*x[axes[1]] + x[axes[2]] >
                           2*x[axes[3]] + x[axes[4]] + x[axes[5]])
            a, b, c = group
            left = x[a]+x[b]+x[c]
            return table[4*left + sum(x)-left]
        pairs = [(x, label(x)) for x in split]
        yield pairs[:12], pairs[12:]


def score(answers, held):
    preds = [answers[INDEX[x]] for x, _ in held]
    correct = sum(y == p for (_, y), p in zip(held, preds, strict=True))
    return dict(correct=correct, wrong=len(held)-correct-preds.count(None),
                held=preds.count(None), predictions=preds)


def audit(seed, regime):
    prior, gate = BASE, GATE
    for step, (rows, test) in enumerate(stream(seed, regime)):
        warm = infer(rows, prior)
        cold = infer(rows)
        leader = max(prior, key=prior.get)
        fixed = infer(rows, {k: float(k == leader) for k in NAMES})
        baseline = forecasts(*fit(rows))
        # No held-out outcomes or predictions are used to set the next prior.
        final = adapt(rows, prior, gate)
        fresh_gate = adapt(rows, BASE, GATE)
        following = final['next_prior']
        gate = final['next_gate']
        yield dict(seed=seed, regime=regime, step=step, leader=leader,
                   strategy=final['strategy'], prior=prior, posterior=final['weights'], mixture=final['mixture'],
                   training=rows, test=test,
                   scores={name: score(a, test) for name, a in (
                       ('previous', baseline), ('locked', fixed['answers']),
                       ('cold', cold['answers']), ('ungated', warm['answers']), ('reset', fresh_gate['answers']), ('adaptive', final['answers']))})
        prior = following


def demo():
    history = []
    prior, gate = BASE, GATE
    for step, (rows, test) in enumerate(stream(42420, 'change')):
        run = episode(rows, prior, gate)
        stats = score(run['result']['answers'], test)
        del stats['predictions']
        history.append(dict(task=step+1, initial=run['trace'][0]['before'],
                            final=run['result']['strategy'],
                            refuted_at=[j+1 for j, r in enumerate(run['trace']) if r['refuted']],
                            **stats))
        prior, gate = run['next_prior'], run['next_gate']
    return dict(training_per_task=12, unseen_per_task=52, grouping_changes_at_task=7, history=history)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start', type=int, default=42600)
    parser.add_argument('--count', type=int, default=40)
    args = parser.parse_args()
    for regime in REGIMES:
        for seed in range(args.start, args.start+args.count):
            for row in audit(seed, regime):
                print(json.dumps(row, sort_keys=True))
