import gzip, json, sys
from collections import Counter, defaultdict
from pathlib import Path
from study24 import world, FAMILIES
from julius.simulation import plan, select
from julius.core import require, canonical, fingerprint

SEEDS = range(251000, 251032)
ARMS = ('none', 'split', 'directed', 'greedy', 'fixed', 'adaptive')


def run(seed, family, arm, reverse):
    rows, targets, observe = world(seed, family)
    if reverse:
        rows.reverse()
    steps = []
    leaves = 0
    for j in range(2):
        if arm in ARMS[:3]:
            d = select(rows, targets, method=arm)
        elif arm == 'fixed' and j:
            d = dict(reason='committed', question=committed)
        else:
            d = plan(rows, targets, depth=1 if arm == 'greedy' else 2-j, fixed=arm == 'fixed')
            leaves += d.get('simulation', {}).get('leaves', 0)
        x = d['question']
        if x is None:
            break
        if arm == 'fixed' and not j:
            committed = d['simulation']['hypothetical'][0]['next']
        require(x not in targets and x not in dict(rows), 'leak')
        y = observe(x)
        steps.append([d, y])
        rows.append((x, y))
    answers = select(rows, targets, method='none')['answers']
    held = answers.count(None)
    wrong = sum(a is not None and a != observe(t) for a, t in zip(answers, targets, strict=True))
    return dict(steps=steps, answers=answers, metrics=dict(correct=16-held-wrong, wrong=wrong,
                held=held, questions=len(steps), leaves=leaves, loss4=24*wrong+4*held+len(steps)))


def study(reverse=False):
    records = {}
    totals = defaultdict(Counter)
    scores = defaultdict(Counter)
    for seed in reversed(SEEDS) if reverse else SEEDS:
        for f in FAMILIES:
            for arm in ARMS:
                r = run(seed, f, arm, reverse)
                records[f'{seed}/{f}/{arm}'] = r
                totals[f+'/'+arm].update(r['metrics'])
                if f in FAMILIES[:4]:
                    totals['supported/'+arm].update(r['metrics'])
                    scores[seed][arm] += r['metrics']['loss4']
    margins = {}
    for arm in ARMS[:-1]:
        ds = [s[arm]-s['adaptive'] for s in scores.values()]
        margins[arm] = [sum(ds), sum(ds)-max(ds)]
    passed = all(min(d)>0 for d in margins.values()) and all(
        totals[f+'/adaptive']['wrong'] <= totals[f+'/split']['wrong'] for f in FAMILIES[4:])
    return dict(totals=totals, margins=margins, passed=passed, digest=fingerprint(records)), records


if __name__ == '__main__':
    result, records = study('--reverse' in sys.argv)
    with Path(sys.argv[1]).open('xb') as stream:
        stream.write(gzip.compress(canonical(records), mtime=0))
    print(json.dumps(result, sort_keys=True, indent=2))
