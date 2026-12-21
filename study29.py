"""End-to-end audit, with optional pinned live engines."""
from collections import Counter
from contextlib import nullcontext
from pathlib import Path
import json
import sys
import tempfile
from study23 import ROOT, CTX, prepare, batch, read, outputs, switch, process, parents
from julius.core import require, canonical, ContractError, fingerprint
from julius.modes import Modes, create
from julius.experiment import Simulations
from julius.consolidation import Memory
from julius.nos import AcceleratedMemory
from julius.adaptive_nos import AdaptiveMemory

RULES = dict(and_rule=lambda x:x[1]&x[3], parity3=lambda x:x[0]^x[1]^x[4],
             nested=lambda x:x[0]^(x[1]&x[2]), pair_equal=lambda x:int(x[0]==x[5]))
RULES['and'] = RULES.pop('and_rule')
RULES['constant'] = lambda x: 0


def enter(db, mode):
    switch(db, 'resting')
    switch(db, mode)


def linked(path, key, req, truth, counts):
    q = Simulations(path)
    enter(q, 'exploratory')
    name = 'linked/'+key
    v = q.start(name, dict(job=key, source=key, limit=2), q.status()['anchor'])
    label = RULES[key.split('/')[1]]
    while v['decision']['question'] is not None:
        x = v['decision']['question']
        require(x not in req['targets'], 'protected')
        q = Simulations(path)
        require(q.inspect(name) == v, 'inquiry restart')
        v = q.answer(name, v['anchor'], key, label(x), q.status()['anchor'])
        counts['questions'] += 1
    answers = v['decision']['answers']
    require(all(a is None or a == y for a,y in zip(answers,truth,strict=True)), 'linked error')
    counts['linked_correct'] += len(answers)-answers.count(None)
    counts['linked_held'] += answers.count(None)
    enter(q, 'consolidation')
    db = AdaptiveMemory(path)
    receipt = db.archive(key, [name], db.status()['anchor'])
    enter(db, 'exploratory')
    spec = dict(source=key, targets=req['targets'], known=[], memory=key, anchor=receipt['anchor'])
    result = db.start(key, spec, db.status()['anchor'])
    require(result['imported'] == receipt['observations'] and result['decision']['answers'] == answers,
            'transfer drift')
    controllers = [Memory(path), AcceleratedMemory(path), AdaptiveMemory(path)]
    for _ in range(3):
        for m in controllers:
            require(m.inspect(key) == result, 'controller disagreement')
            counts['matched_views'] += 1
    require(all(m.stats()['hits'] >= 1 for m in controllers[1:]), 'cache cold')
    db.withdraw(key, db.show(key)['anchor'], 'audit retirement')
    for m in controllers:
        try:
            m.inspect(key)
        except ContractError as exc:
            require(str(exc) == 'stale receipt', 'unexpected refusal')
            counts['retired_blocked'] += 1
        else:
            raise AssertionError('retired source reused')
    counts['linked_jobs'] += 1


def study(paths=()):
    require(len(paths) in (0,2), 'expected both pinned archives or neither')
    frozen = read(ROOT/'fresh20.gz')
    cases = list(batch())
    lookup = {canonical(prepare(r, *CTX.values(), 2)["request"]):k for k,r,_ in cases}
    require(len(lookup) == len(cases), 'ambiguous packet')
    counts = Counter()
    with (parents(paths) if paths else nullcontext()) as roots, tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'integration.db'
        create(path, 512)
        m = Modes(path)
        def infer(request):
            ref = frozen[lookup[canonical(request)]]
            data = process(request, roots) if roots else ref
            require(canonical(data) == canonical(ref), 'engine drift')
            return data
        for i in range(0, len(cases), 2):
            pair = cases[i:i+2]
            enter(m, 'accelerated' if i%4 else 'interactive')
            chunks = [pair] if i%4 else [[item] for item in pair]
            for chunk in chunks:
                views = m.submit({k:r for k,r,_ in chunk}, infer, m.status()['anchor'], **CTX)
                for k,r,truth in chunk:
                    v = views[k]
                    require(v == Modes(path).show(k) and v['outputs'] == outputs(frozen[k]), 'reopen')
                    counts[r['domain']] += 1
                    for a,y in zip(v['outputs']['julius'],truth,strict=True):
                        counts['held' if a is None else 'correct' if a == y else 'wrong'] += 1
        enter(m, 'experimental')
        for k,r,truth in cases[::8]:
            before = m.show(k)
            trial = m.submit({k:r}, lambda _:frozen[k], m.status()['anchor'], **CTX)[k]
            m.judge(k, trial['anchor'], truth, m.status()['anchor'])
            require(before == m.show(k), 'trial overwrite')
            counts['isolated_trials'] += 1
        enter(m, 'consolidation')
        require(m.consolidate(m.status()['anchor'])['complete'] == len(cases), 'index')
        for k,r,truth in cases:
            if r['domain'] == 'bits':
                linked(path, k, r, truth, counts)
        enter(m, 'consolidation')
        counts['remaining'] = m.consolidate(m.status()['anchor'])['complete']
        require(counts['remaining'] == 48, 'retirement index')
        switch(m, 'resting')
    return dict(counts=counts, reference=fingerprint(frozen))


if __name__ == '__main__':
    print(json.dumps(study(sys.argv[1:]), indent=2, sort_keys=True))
