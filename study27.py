"""Functional comparisons and optional non-deterministic local timing."""
import json
import platform
import sys
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from julius.core import require, fingerprint
from julius.curiosity import library, DOMAIN
from julius.simulation import plan as original
from julius.nos import AcceleratedMemory, plan
from julius.consolidation import Memory
from julius.experiment import Simulations
from julius.modes import create
from study24 import world, FAMILIES

ROOT = Path(__file__).resolve().parent


def requests():
    for seed in range(271000, 271032):
        for family in FAMILIES:
            rows, targets, _ = world(seed, family)
            yield rows, targets


def compare():
    outputs = []
    for rows, targets in requests():
        masked = [x for x in DOMAIN if x not in targets and x not in dict(rows)][:8]
        for blocked in ([], masked):
            for depth, fixed in ((0, False), (1, False), (2, False), (2, True)):
                ref = original(rows, targets, blocked, depth, fixed)
                for evidence in (rows, rows[::-1]):
                    actual = plan(evidence, targets, blocked, depth, fixed)
                    require(actual == ref, 'decision mismatch')
                    outputs.append(actual)
    return dict(comparisons=len(outputs), digest=fingerprint(outputs))


def setup(path):
    create(path)
    q = Simulations(path)
    q.switch('exploratory', q.status()['anchor'])
    spec = json.loads((ROOT/'example25.json').read_bytes())
    v = q.start('old', spec, q.status()['anchor'])
    for y in (1, 0):
        v = q.answer('old', v['anchor'], v['source'], y, q.status()['anchor'])
    m = Memory(path)
    m.switch('consolidation', m.status()['anchor'])
    receipt = m.archive('history', ['old'], m.status()['anchor'])
    m.switch('exploratory', m.status()['anchor'])
    for key in ('new', 'second'):
        request = dict(source=spec['source'], known=[], targets=spec['targets'],
                       memory='history', anchor=receipt['anchor'])
        m.start(key, request, m.status()['anchor'])


def measure():
    library()
    cases = list(requests())
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'test.db'
        setup(path)
        def inspect(factory, count):
            db = factory(path)
            return [db.inspect(('new', 'second')[i%2]) for i in range(count)]
        def timing(functions):
            times = {k: [] for k in functions}
            for i in range(9):
                order = list(functions)
                if i % 2:
                    order.reverse()
                results = {}
                for k in order:
                    start = perf_counter_ns()
                    results[k] = functions[k]()
                    times[k].append(perf_counter_ns()-start)
                require(all(v == results['base'] for v in results.values()), 'timing disagreement')
            mids = {k: median(v) for k, v in times.items()}
            return dict(ns=times, median_ns=mids, ratio=mids['base']/mids['nos'])
        results = dict(system=platform.system(), python=platform.python_version(),
                       planning=timing(dict(base=lambda: [original(*c) for c in cases],
                                            nos=lambda: [plan(*c) for c in cases])))
        for n in (1, 32):
            results[str(n)] = timing(dict(base=lambda: inspect(Memory, n),
                                         nos=lambda: inspect(AcceleratedMemory, n),
                                         disabled=lambda: inspect(lambda p: AcceleratedMemory(p, 0), n)))
        return results


if __name__ == '__main__':
    print(json.dumps(measure() if '--time' in sys.argv else compare(), indent=2))
