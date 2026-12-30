"""Paired, deterministic evaluation. No evaluator labels enter the planner."""
import argparse
import json
from random import Random
from julius.curiosity import DOMAIN, select
from julius.exploration import choices, decide, fit, forecasts, observe, validate

POLICIES = ('passive', 'legacy', 'random', 'rotation', 'adaptive', 'checked')


def worlds(seed, family):
    rng = Random(seed)
    sources, truth, test = {}, {}, {}
    for name in 'ABC':
        points = rng.sample(DOMAIN, 64)
        axes = rng.sample(range(6), rng.randrange(4, 7))
        table = rng.randrange(1, 255)
        if family == 'outside':
            labels = [rng.randrange(2) for _ in DOMAIN]
        elif family == 'native' or name == 'A':
            labels = [(table >> (4*x[axes[0]]+2*x[axes[1]]+x[axes[2]])) & 1 for x in DOMAIN]
        else:
            labels = [sum(x[i] for i in axes) % 2 if name == 'B' else
                      int(sum(x[i] for i in axes) > len(axes)//2) for x in DOMAIN]
        truth[name] = dict(zip(DOMAIN, labels, strict=True))
        sources[name] = dict(known=[[x, truth[name][x]] for x in points[:12]], allowed=points[12:28])
        test[name] = points[28:]
    return sources, truth, test


def trial(seed, family, policy, budget=24):
    initial, truth, test = worlds(seed, family)
    sources = validate(initial, budget)
    rng = Random(seed + 100000)
    trace = []
    checks = dict.fromkeys(sources, 0)
    cursor = 0
    for _ in range(0 if policy == 'passive' else budget):
        q = None
        if policy in ('adaptive', 'checked'):
            q, _ = decide(sources, checks=checks)
            if q and q['kind'] == 'check':
                if policy == 'adaptive':
                    break
                checks[q['source']] += 1
        elif policy == 'random':
            options = [item for k, spec in sources.items() for _, item in choices(k, spec)[0]]
            if options:
                q = rng.choice(options)
        else:
            for _ in sources:
                k = 'ABC'[cursor % 3]
                cursor += 1
                spec = sources[k]
                if policy == 'legacy':
                    blocked = set(DOMAIN) - set(spec['allowed']) - {x for x, y in spec['known']}
                    old = select(spec['known'], forbidden=sorted(blocked))
                    if old['question'] is not None:
                        q = dict(source=k, input=old['question'], votes=old['votes'], native_votes=old['votes'])
                else:
                    q, _ = decide({k: spec}, checks={k: 3})
                if q:
                    break
        if q is None:
            break
        k, x = q['source'], q['input']
        if x in test[k] or x not in initial[k]['allowed']:
            raise AssertionError('protected label request')
        trace.append(observe(sources, q, truth[k][x]))
    reports = decide(sources, checks=checks)[1] if policy == 'checked' else None
    correct = wrong = held = inconsistent = 0
    for k, spec in sources.items():
        state, cols = fit(spec['known'], expand=policy != 'legacy')
        inconsistent += int(not state)
        predictions = reports[k]['answers'] if reports else forecasts(state, cols)
        answers = dict(zip(DOMAIN, predictions, strict=True))
        for x in test[k]:
            if answers[x] is None:
                held += 1
            elif answers[x] == truth[k][x]:
                correct += 1
            else:
                wrong += 1
    return dict(budget=budget, seed=seed, family=family, policy=policy, calls=len(trace), correct=correct,
                wrong=wrong, held=held, inconsistent=inconsistent, trace=trace)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start', type=int, default=42000)
    parser.add_argument('--count', type=int, default=40)
    parser.add_argument('--budget', type=int, default=24)
    args = parser.parse_args()
    for family in ('native', 'mixed', 'outside'):
        for seed in range(args.start, args.start + args.count):
            for policy in POLICIES:
                print(json.dumps(trial(seed, family, policy, args.budget), sort_keys=True), flush=True)
