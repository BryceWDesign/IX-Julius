"""Concentrate missing coverage on overlapping three-bit input patterns."""
from study29 import ROOT, CTX, batch, linked, create, Modes, enter, parents, process, require, canonical, Counter
from random import Random
from julius.curiosity import DOMAIN
from study29 import RULES
from contextlib import nullcontext
from pathlib import Path
import tempfile, json, sys


def sparse(paths=(), record=False):
    archive = ROOT/'sparse29.json'
    packets = {} if record else json.loads(archive.read_bytes())
    counts = Counter()
    with tempfile.TemporaryDirectory() as tmp, (parents(paths) if paths else nullcontext()) as roots:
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
                data = process(request,roots) if roots else packets[k]
                if record:
                    packets[k] = data
                require(canonical(packets[k]) == canonical(data), 'sparse drift')
                return data
            m.submit({k:req}, infer, m.status()['anchor'], **CTX)
            linked(path,k,req,truth,counts)
    require(counts['questions'] > 0, 'no inquiries')
    if record:
        with archive.open('xb') as f:
            f.write(canonical(packets))
    return counts


if __name__ == '__main__':
    print(json.dumps(sparse(sys.argv[1:]), sort_keys=True, indent=2))
