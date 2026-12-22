"""Run an experimental six-input learner beside both native engines."""
import argparse
import json
from hashlib import sha256
from pathlib import Path

from julius.bundled import infer
from julius.interactions import Readout
from julius.neural import Network
from julius.specialization import Specialists, sparse_batch


def checked(rows, net):
    result = {}
    for x, y in rows:
        net.vector(x)
        key = tuple(x)
        if key in result or type(y) is not int or y not in (0, 1):
            raise ValueError('duplicate example or invalid label')
        result[key] = y
    return result


def extend(net, rows, adapt):
    if not adapt:
        net.fit(rows)
        return []
    if len(rows) < 8:
        raise ValueError('adaptation requires eight or more new examples')
    split = len(rows) - max(2, len(rows)//5)
    net.fit(rows[:split])
    log = net.optimize(rows[:split], rows[split:])
    net.fit(rows[split:], 1)
    return log


def checkpoint(data):
    body = json.dumps(data, sort_keys=True, separators=(',', ':'))
    return dict(data=data, sha256=sha256(body.encode()).hexdigest())


def run(request, size=999, adapt=False, prior=None, source='default', interactions=False,
        specialize=False):
    numeric = request['domain']=='numbers'
    if request['domain']!='bits' and not (numeric and specialize):
        raise ValueError('use bits or --specialize for six-number binary classification')
    interactions = interactions or specialize
    net = Network(size, interactions=interactions, numeric=numeric)
    if numeric and (len(request['train']) != 10 or len(request['audit'])>4 or
                    len(request['pool'])<2):
        raise ValueError('numeric label budget must reserve two probes')
    train = checked(request['train'],net)
    others = checked(request['audit'] + request['pool'],net)
    for x in request['targets']:
        net.vector(x)
    targets = set(map(tuple,request['targets']))
    if (not train or not request['audit'] or not targets or set(train) & set(others)
            or targets & (set(train) | set(others))):
        raise ValueError('need nonempty train, audit and targets with disjoint roles')
    version = 4 if numeric else 3 if specialize else 2 if interactions else 1
    seen = set()
    stages = []
    if prior is not None:
        data = prior['data']
        if (checkpoint(data) != prior or data['format'] != version or data['size'] != size
                or data['source'] != source or len(data['stages']) > 64):
            raise ValueError('invalid checkpoint, population or source')
        for stage in data['stages']:
            old = checked(stage['rows'],net)
            if not old or seen.intersection(old) or not old.items() <= train.items():
                raise ValueError('earlier observations must remain in current training data')
            seen.update(old)
            extend(net, list(old.items()), stage['adapt'])
            stages.append(stage)
    added = [(x,y) for x,y in train.items() if x not in seen]
    history = []
    if added:
        history = extend(net, added, adapt)
        stages.append(dict(rows=added, adapt=adapt))
    state = checkpoint(dict(format=version, source=source, size=size, stages=stages))
    # Freeze predictions for every candidate before using any audit or probe replies.
    inputs = [x for x,y in request['audit'] + request['pool']] + request['targets']
    readout = None
    plan = None
    mode = 'original'
    if interactions:
        specialist = Specialists(net,train) if specialize else None
        if specialist and specialist.consistent:
            readout = specialist
            mode = 'projection'
            scores,plan = sparse_batch(net, readout, inputs, overrides=specialist.units)
        else:
            mode = 'products'
            readout = Readout([net.features(x) for x in train], list(train.values()))
            scores,plan = sparse_batch(net, readout, inputs)
        hits = plan['batch_hits']
    else:
        scores, hits = net.batch(inputs)
    base = infer(request)
    n = len(request['audit'])
    indices = list(range(n)) + [n+i for i in base['probes']]
    passed = all((mode != 'projection' or scores[i] != .5) and
                 int(scores[i] >= .5) == others[tuple(inputs[i])] for i in indices)
    permitted = passed and (readout is None or readout.consistent)
    decisions = []
    for d, score in zip(base['decisions'], scores[len(others):], strict=True):
        proposal = int(score >= .5) if permitted and abs(score-.5) >= .10 else None
        # Never overrule evidence or resolve a conflict with a neural guess.
        eligible = d['status'] != 'conflict' and all(d[k] is None for k in
                                                      ('combined','julius','direct'))
        decisions.append(dict(score=score, neural=proposal, eligible=eligible,
                              experimental=proposal if eligible else d['combined']))
    return dict(mode=mode, execution=plan, interactions=interactions, training_consistent=readout.consistent if readout else None,
                baseline=base, decisions=decisions, audit_pass=passed, checks=len(indices),
                initial=size, population=len(net.units), groups=len(net.groups),
                edges=net.cost()-len(net.units), updates=net.steps, new_rows=len(added),
                spikes=sum(u.events for u in net.units), batch_hits=hits,
                changes=history, source=source), state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('request', type=Path)
    parser.add_argument('--size', type=int, default=999)
    parser.add_argument('--adapt', action='store_true')
    parser.add_argument('--interactions', action='store_true')
    parser.add_argument('--specialize', action='store_true')
    parser.add_argument('--source')
    parser.add_argument('--resume', type=Path)
    parser.add_argument('--save', type=Path)
    args = parser.parse_args()
    if (args.resume or args.save) and not args.source:
        parser.error('persistent learning requires an explicit --source revision')
    prior = json.loads(args.resume.read_bytes()) if args.resume else None
    result, state = run(json.loads(args.request.read_bytes()), args.size, args.adapt,
                        prior, args.source or 'default', args.interactions, args.specialize)
    if args.save:
        with args.save.open('x', encoding='utf8') as f:
            json.dump(state, f)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
