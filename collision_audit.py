"""Compare sequential policies on identical, ordered feedback streams."""
import argparse
import json
from random import Random
from analogy_audit import case, score, PAIRS
from julius.collision import Monitor

SCENARIOS = ('stable','reversal','temporary','late','partial','noise','feature')


def trial(seed, source, dest):
    request, truth = case(seed, 'local', source, dest)
    monitor = Monitor(request)
    rng = Random(seed+991)
    changed = set(rng.sample(range(22), 4))
    for scenario in SCENARIOS:
        if scenario != 'stable':
            monitor = Monitor(request)
        original = monitor.rules['original']
        answers, frozen, reactive, observed = [], [], [], []
        stopped = False
        flip = 0
        for i in range(22):
            decision = monitor.next()
            answers.append(decision['answer'])
            p = original[i]
            frozen.append(None if stopped else p)
            reactive.append(None if p is None else p ^ flip)
            # Only now does the test environment reveal the next label.
            y = truth[i]
            if scenario == 'noise':
                y = rng.randrange(2)
            elif (scenario == 'reversal' or (scenario == 'temporary' and i < 11)
                  or (scenario == 'late' and i >= 10) or (scenario == 'partial' and i in changed)):
                y ^= 1
            elif scenario == 'feature':
                from julius.analogy import views
                x = request['receiver']['inputs'][i]
                reading = next(iter(views(dest, x).values()))
                y ^= reading[seed%6]
            observed.append(y)
            if p is not None:
                stopped |= p != y
                flip = p ^ y
            monitor.observe(y)
        yield dict(seed=seed, source=source, dest=dest, scenario=scenario, feedback=observed,
                   events=[[t['index'],t['event'],t['policy'],t['pending']]
                           for t in monitor.trace if t['event'] != 'observe'],
                   scores={key:score(values,observed) for key,values in
                           [('original',original),('suspend',frozen),('reactive',reactive),
                            ('verified',answers)]})


def demo():
    row = next(r for r in trial(43001,'numbers','grids') if r['scenario']=='reversal')
    return dict(scenario=row['scenario'], events=row['events'], scores=row['scores'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start', type=int, default=44100)
    parser.add_argument('--count', type=int, default=40)
    args = parser.parse_args()
    for source, dest in PAIRS:
        for seed in range(args.start,args.start+args.count):
            for row in trial(seed,source,dest):
                print(json.dumps(row, sort_keys=True))
