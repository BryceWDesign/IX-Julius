"""Check a Boolean intervention planner against a separate exhaustive circuit simulator."""
from itertools import product
from random import Random
import json
import operator
from julius.collision import intervene

OPS = (operator.and_, operator.or_, operator.xor, lambda a,b: int(not (a and b)))


def check(seed):
    rng = Random(seed)
    roots = {k:rng.randrange(2) for k in 'abcd'}
    gates = {}
    equations = []
    for node in 'efghij':
        a, b = rng.sample(list(roots)+list(gates), 2)
        op = rng.choice(OPS)
        gates[node] = (op, a, b)
        equations.append(dict(node=node, parents=[a,b],
                              table=[op(i,j) for i,j in product(range(2), repeat=2)]))
    def val(node, fixed):
        if node in fixed:
            return fixed[node]
        if node in roots:
            return roots[node]
        op, a, b = gates[node]
        return op(val(a, fixed), val(b, fixed))
    goal = 1-val('j', {})
    allowed = rng.sample(list('abcdefgh'), 5)
    solutions = []
    unsafe = 0
    for states in product((None,0,1), repeat=5):
        fixes = {k:v for k,v in zip(allowed, states, strict=True) if v is not None}
        if len(fixes) <= 2 and val('j', fixes) == goal:
            if val('i', fixes) == val('i', {}):
                solutions.append(fixes)
            else:
                unsafe += 1
    spec = dict(roots=roots, equations=equations, allowed=allowed, protected=['i'], goal={'j':goal})
    report = intervene(spec)
    size = min(map(len,solutions), default=None)
    expected = [s for s in solutions if len(s)==size]
    if sorted(map(sorted_items, expected)) != sorted(map(sorted_items, report['minimal'])):
        raise AssertionError(seed)
    for attempt in report['attempts']:
        actions = attempt['actions']
        actual = {k:val(k, actions) for k in 'abcdefghij'}
        if (report['baseline'] | attempt['changes'] != actual or
                attempt['goal_met'] != (actual['j']==goal) or
                bool(attempt['violations']) != (actual['i']!=val('i', {}))):
            raise AssertionError((seed, actions))
    return dict(seed=seed, model=spec, minimum=size, unsafe=unsafe, solutions=expected,
                checked=len(report['attempts']))


def sorted_items(d):
    return sorted(d.items())


if __name__ == '__main__':
    for seed in range(44500,45500):
        print(json.dumps(check(seed),sort_keys=True))
