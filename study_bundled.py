"""Live end-to-end integration audit of the locally included engines.

Derived from the original Study 29 harness. The source resolver is explicit
and no recorded result is used in place of live inference for the 84 main and
sparse jobs. Historical trial replays remain labeled as replays.
"""
from collections import Counter
from pathlib import Path
import json
import tempfile
from random import Random
from study29 import ROOT, CTX, prepare, batch, read, outputs, switch, process, linked, enter, Modes, create
from julius.core import require, canonical, fingerprint
from julius.curiosity import DOMAIN



def study(roots):
    require(set(roots) == {'zero', 'vincent'}, 'both bundled engines required')
    frozen = read(ROOT/'fresh20.gz')
    cases = list(batch())
    lookup = {canonical(prepare(r, *CTX.values(), 2)["request"]):k for k,r,_ in cases}
    require(len(lookup) == len(cases), 'ambiguous packet')
    counts = Counter()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'integration.db'
        create(path, 512)
        m = Modes(path)
        def infer(request):
            ref = frozen[lookup[canonical(request)]]
            data = process(request, roots)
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


def sparse(roots):
    require(set(roots) == {'zero', 'vincent'}, 'both bundled engines required')
    packets = json.loads((ROOT/'sparse29.json').read_bytes())
    counts = Counter()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'short.db'
        create(path, 128)
        m = Modes(path)
        for i in range(12):
            rng = Random(291000+i)
            f = lambda x: 0
            k = 'bits/constant/'+str(291000+i)
            common = [x for x in DOMAIN if x[:2] != (1,1)]
            rare = [x for x in DOMAIN if x[:2] == (1,1)]
            rng.shuffle(common)
            rng.shuffle(rare)
            pool = common[44:]+rare[:8]
            rng.shuffle(pool)
            targets = rare[8:]
            def pairs(xs):
                return [[list(x), f(x)] for x in xs]
            req = dict(domain='bits', train=pairs(common[:40]), audit=pairs(common[40:44]),
                       pool=pairs(pool), targets=list(map(list, targets)))
            truth = list(map(f, targets))
            enter(m, 'interactive')
            def infer(request):
                data = process(request, roots)
                require(canonical(packets[k]) == canonical(data), 'sparse drift')
                return data
            m.submit({k:req}, infer, m.status()['anchor'], **CTX)
            linked(path,k,req,truth,counts)
    require(counts['questions'] > 0, 'no inquiries')
    return counts
