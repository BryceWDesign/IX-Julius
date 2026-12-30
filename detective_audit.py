"""Paired diagnostic trials with a separate forward evaluator."""
import argparse
from itertools import product
import json
import operator
from random import Random
from julius.detective import Case

OPS = (operator.and_,operator.or_,operator.xor)
SCENARIOS = ('clean','one_bad','copies','two_bad','bad_probe')
METHODS = ('passive','random','balanced','greedy','planned','trust_all','fewest_conflicts')


def scene(seed, scenario):
    rng = Random(seed)
    roots = list('abcdef')
    actual = tuple(rng.randrange(2) for _ in roots)
    equations, gates = [], {}
    for i in range(18):
        name = f's{i:02d}'
        a,b = rng.sample(roots if i < 8 else roots+list(gates),2)
        op = rng.choice(OPS)
        gates[name] = (op,a,b)
        equations.append(dict(node=name, parents=[a,b],
                              table=[op(x,y) for x,y in product(range(2), repeat=2)]))

    def evaluate(bits):
        values = dict(zip(roots,bits))
        for k,(op,a,b) in gates.items():
            values[k] = op(values[a],values[b])
        return values

    truth = evaluate(actual)
    sensors = rng.sample(list(gates),18)
    reports = []
    for i,k in enumerate(sensors[:6]):
        bad = (i==0 and scenario in ('one_bad','copies','two_bad')) or (i==1 and scenario=='two_bad')
        reports.append(dict(source=f'R{i}',node=k,value=truth[k]^int(bad)))
    if scenario=='copies':
        reports += [dict(reports[0]) for _ in range(12)]
    targets = rng.sample(roots,3)
    spec = dict(roots=roots,equations=equations,reports=reports,targets=targets,
                allowed=sensors[6:]+[k for k in roots if k not in targets],faults=1,budget=3)
    return spec, truth, evaluate


def trial(seed, scenario):
    spec, truth, evaluate = scene(seed,scenario)
    engine = Case(spec)
    strict = Case(dict(spec,faults=0))
    worlds = []
    for bits in product(range(2),repeat=6):
        w = evaluate(bits)
        conflicts = {r['source'] for r in spec['reports'] if w[r['node']] != r['value']}
        if len(conflicts)<=1:
            worlds.append((w,conflicts))
    scores = {}
    for method in METHODS:
        agent = strict if method=='trust_all' else engine
        replies = []
        while True:
            out = agent.explain(replies)
            possible = [(w,bad) for w,bad in worlds if all(w[k]==y for k,y in replies)
                        and (agent is engine or not bad)]
            observed = {tuple(h['roots'][k] for k in spec['roots']) for h in out['alternatives']}
            if observed != {tuple(w[k] for k in spec['roots']) for w,_ in possible}:
                raise AssertionError((seed,scenario,method))
            for k,y in out['answers'].items():
                distinct = {w[k] for w,_ in possible}
                if y != (next(iter(distinct)) if len(distinct)==1 else None):
                    raise AssertionError('consensus drift')
            if method=='passive' or not out['question']:
                break
            node = out['question']
            if method in ('random','balanced','greedy'):
                choices = sorted(k for k in spec['allowed'] if len({w[k] for w,_ in possible})==2)
                if method=='random':
                    node = Random(seed*10+len(replies)).choice(choices)
                elif method=='balanced':
                    node = min(choices,key=lambda k:abs(sum(2*w[k]-1 for w,_ in possible)))
                else:
                    node = agent.explain(replies,1)['question']
            if node not in spec['allowed'] or node in spec['targets']:
                raise AssertionError('unauthorized measurement')
            replies.append([node,truth[node]^int(scenario=='bad_probe' and not replies)])
        if method=='planned':
            cautious = out['cautious']
            successes = sum(y==truth[k] for k,y in cautious.items())
            deferred = list(cautious.values()).count(None)
            if successes+deferred != 3:
                raise AssertionError('relaxed answer violated fault model')
            scores['cautious'] = dict(correct=successes,wrong=3-successes-deferred,held=deferred,replies=replies,
                                      answers=cautious,worlds=len(possible),suspects=[])
        answers = out['answers']
        if method=='fewest_conflicts' and possible:
            best = min(len(b) for _,b in possible)
            values = {k:{w[k] for w,b in possible if len(b)==best} for k in spec['targets']}
            answers = {k:next(iter(v)) if len(v)==1 else None for k,v in values.items()}
        correct = sum(y==truth[k] for k,y in answers.items())
        held = list(answers.values()).count(None)
        scores[method] = dict(correct=correct,wrong=3-held-correct,held=held,
            replies=replies,answers=answers,worlds=len(possible),suspects=out['incompatible_sources'])
    return dict(seed=seed,scenario=scenario,truth={k:truth[k] for k in spec['targets']},scores=scores)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--start', type=int, default=45100)
    p.add_argument('--count', type=int, default=100)
    args = p.parse_args()
    for seed in range(args.start,args.start+args.count):
        for scenario in SCENARIOS:
            print(json.dumps(trial(seed,scenario),sort_keys=True))
