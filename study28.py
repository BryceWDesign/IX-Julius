"""Matched transfer inspection streams, timing and separate traced allocations."""
import gc
import json
import platform
import sys
import tempfile
import tracemalloc
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from julius.core import require
from julius.adaptive_nos import AdaptiveMemory
from julius.nos import AcceleratedMemory
from julius.consolidation import Memory
from julius.experiment import Simulations
from julius.modes import create
from study24 import world

STREAMS = dict(single=[0], scan=list(range(26)), repeated=[0]*32,
               mixed=[0,1]*2+sum(([i,i+1,i+2,i+3,0,1] for i in range(2,26,4)), []),
               shifting=[0,1,2,3]*4+[4,5,6,7]*4, overflow=list(range(6))*5)
ARMS = dict(base=Memory, fixed=lambda p: AcceleratedMemory(p,4),
            adaptive=lambda p: AdaptiveMemory(p,4,512))


def setup(path, count=26):
    create(path, allowance=500)
    q, m = Simulations(path), Memory(path)
    for i in range(count):
        rows, targets, observe = world(281000+i, 'majority')
        source = 'world'+str(i)
        q.switch('exploratory', q.status()['anchor'])
        spec = dict(known=rows, targets=targets, source=source, limit=2)
        v = q.start(source, spec, q.status()['anchor'])
        while v['decision']['question'] is not None:
            y = observe(tuple(v['decision']['question']))
            v = q.answer(source, v['anchor'], source, y, q.status()['anchor'])
        m.switch('consolidation', m.status()['anchor'])
        r = m.archive(source, [source], m.status()['anchor'])
        m.switch('exploratory', m.status()['anchor'])
        req = dict(known=[], targets=targets, source=source, memory=source, anchor=r['anchor'])
        v = m.start('q'+str(i), req, m.status()['anchor'])
        require(v['imported'] == r['observations'], 'fixture')
        m.switch('resting', m.status()['anchor'])


def check(path):
    report = {}
    for name, stream in STREAMS.items():
        dbs = {k: f(path) for k, f in ARMS.items()}
        for i in stream:
            views = [m.inspect('q'+str(i)) for m in dbs.values()]
            require(views[0] == views[1] == views[2], 'view drift')
            s = dbs['adaptive'].stats()
            require(s['encoded_bytes'] <= 512 and s['entries'] <= 4 and s['tracked'] <= 8, 'limit')
        report[name] = dict(requests=len(stream), fixed=dbs['fixed'].stats(), adaptive=s)
    return report


def run(factory, path, stream):
    db = factory(path)
    for i in stream:
        db.inspect('q'+str(i))
    return db


def measure(path):
    out = dict(system=platform.system(), python=platform.python_version(), streams={})
    for name, stream in STREAMS.items():
        times = {k: [] for k in ARMS}
        for i in range(9):
            order = list(ARMS)
            j = i%3
            for k in order[j:]+order[:j]:
                start = perf_counter_ns()
                db = run(ARMS[k], path, stream)
                times[k].append(perf_counter_ns()-start)
                del db
        allocations = {}
        for k, factory in ARMS.items():
            gc.collect()
            tracemalloc.start()
            db = run(factory, path, stream)
            gc.collect()
            retained, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            allocations[k] = dict(retained=retained, peak=peak)
            del db
        out['streams'][name] = dict(ns=times, median_ns={k:median(v) for k,v in times.items()},
                                    traced_bytes=allocations)
    return out


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'profiles.db'
        setup(path)
        report = check(path)
        print(json.dumps(measure(path) if '--time' in sys.argv else report, indent=2))
