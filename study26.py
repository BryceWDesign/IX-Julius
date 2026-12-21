import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
from study24 import world, FAMILIES, DOMAIN
from julius.core import canonical, fingerprint, require
from julius.simulation import plan
from julius.rehearsal import transfer

SEEDS = range(261000, 261032)
CASES = FAMILIES + ('declared', 'silent')
ARMS = ('cold', 'blind', 'checked')


def ask(rows, targets, label, blocked=()):
    rows = [(tuple(x), y) for x, y in rows]
    trace = []
    for depth in (2, 1, 0):
        d = plan(rows, targets, blocked, depth)
        x = d['question']
        if x is None:
            return rows, trace, d
        require(x not in targets and x not in blocked and x not in dict(rows), 'protected')
        y = label(x)
        rows.append((x, y))
        trace.append([x, y])


def trial(seed, case, reverse):
    rows, targets, old = world(seed, case)
    free = [x for x in DOMAIN if x not in targets and x not in dict(rows)]
    prior = [(x, old(x)) for x in Random(seed+99).sample(free, 12)]
    if reverse:
        rows.reverse()
        prior.reverse()
    past, replies, _ = ask(prior, targets, old, list(dict(rows)))
    require(all(x not in targets and x not in dict(rows) for x, _ in past), 'prior overlap')
    def current(x):
        return old(x) ^ int(case in ('declared', 'silent'))
    if case in ('declared', 'silent'):
        rows = [(x, current(x)) for x, _ in rows]
    version = 'v2' if case == 'declared' else 'v1'
    combined, status = transfer(past, 'v1', rows, version, targets)
    result = dict(prior=replies, status=status, imported=len(combined)-len(rows))
    for arm, data in zip(ARMS, [rows, rows+past, combined], strict=True):
        _, steps, d = ask(data, targets, current)
        answers = d['answers']
        wrong = sum(a is not None and a != current(t) for a, t in zip(answers, targets, strict=True))
        held = answers.count(None)
        result[arm] = dict(steps=steps, answers=answers, metrics=dict(
            correct=16-wrong-held, wrong=wrong, held=held, questions=len(steps),
            loss4=24*wrong+4*held+len(steps)))
    return result


def study(reverse=False):
    records = {}
    totals = defaultdict(Counter)
    counts = defaultdict(Counter)
    margins = Counter()
    for s in reversed(SEEDS) if reverse else SEEDS:
        for case in CASES:
            item = trial(s, case, reverse)
            records[f'{s}/{case}'] = item
            for group in [case]+(['supported'] if case in CASES[:4] else []):
                counts[group][item['status']] += 1
                counts[group]['prior_questions'] += len(item['prior'])
                counts[group]['imported'] += item['imported']
                for arm in ARMS:
                    totals[group+'/'+arm].update(item[arm]['metrics'])
            if case in CASES[:4]:
                margins[s] += item['cold']['metrics']['loss4']-item['checked']['metrics']['loss4']
            if case == 'declared':
                require(item['cold'] == item['checked'], 'version leak')
    minimum = sum(margins.values())-max(margins.values())
    passed = minimum > 0 and all(totals[c+'/checked']['wrong'] <= totals[c+'/cold']['wrong']
                                 for c in CASES[4:])
    return dict(totals=totals, counts=counts, worst_margin=minimum,
                passed=passed, digest=fingerprint(records)), records


if __name__ == '__main__':
    result, records = study('--reverse' in sys.argv)
    with Path(sys.argv[1]).open('xb') as stream:
        stream.write(gzip.compress(canonical(records), mtime=0))
    print(json.dumps(result, sort_keys=True, indent=2))
