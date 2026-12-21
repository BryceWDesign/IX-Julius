"""Host-side evaluation only. No solver imports."""
from random import Random
from itertools import product
from pathlib import Path
from zipfile import ZipFile
import json

SEEDS=range(171000,171016)
FAMILIES=('threshold','switch','count','gated','sparse','alias')
DOMAIN=list(product((0,1),repeat=6))


def synthetic(seed,family):
    r=Random(seed)
    a,b,c,d,e,f=r.sample(range(6),6)
    xs=r.sample(DOMAIN,64)
    def bit(x):
        if family=='switch':return x[b] if x[a] else x[c]
        if family=='count':return int(sum(x[i] for i in (a,b,c,d))==2)
        return int(x[a]+x[b]+x[c]>=2)
    if family=='alias':
        xs.sort(key=lambda x:x[e]!=x[f])
    seen,probe,test=xs[:32],xs[32:40],xs[40:56]
    source=[]
    for j,q in enumerate((d,e,f)):
        def label(x):
            if family=='gated':return (bit(x)|x[q]) if j==1 else (bit(x)&x[q])
            return bit(x)^x[q]
        pairs=[(x,label(x)) for x in r.sample(xs[:32]+xs[56:],32)]
        source.append(dict(train=pairs[:12 if family=='sparse' else 28],audit=pairs[28:]))
    r.shuffle(source)
    laws=[lambda x:bit(x)^x[e],lambda x:bit(x)&x[f],lambda x:(x[a]^x[b])|(x[d]&x[e])]
    if family=='alias':laws=[lambda x:x[e],lambda x:x[f]]
    cases=[]
    for law in laws:
        pairs=[(x,law(x)) for x in r.sample(seen,24)]
        cases.append((dict(train=pairs[:20],audit=pairs[20:],target=probe+test),
                      [law(x) for x in probe],[law(x) for x in test]))
    return source,cases,[bit(x) for x in DOMAIN]


def patches(example):
    grid=example['input']
    for i,row in enumerate(grid):
        for j,_ in enumerate(row):
            def on(u,v):
                return int(0<=u<len(grid) and 0<=v<len(row) and grid[u][v]!=0)
            yield (on(i,j),on(i-1,j),on(i+1,j),on(i,j-1),on(i,j+1),on(i+1,j+1)),(i,j)


def arc():
    with ZipFile(Path(__file__).with_name('arc17.zip')) as z:
        for name in sorted(z.namelist()):
            if not name.endswith('.json'):continue
            d=json.loads(z.read(name))
            test=d['test'][0]
            if any((len(t['input']),len(t['input'][0]))!=(len(t['output']),len(t['output'][0]))
                   for t in d['train']+[test]):continue
            bank={}
            for t in d['train']:
                for x,(i,j) in patches(t):
                    bank.setdefault(x,[]).append(int(t['output'][i][j]!=0))
            targets={}
            for x,pos in patches(test):targets.setdefault(x,pos)
            rng=Random(Path(name).stem)
            keys=list(targets)
            rng.shuffle(keys)
            keys.sort(key=lambda x:x in bank)
            keys=keys[:16]
            pool=[x for x in bank if x not in keys]
            if len(keys)!=16 or len(pool)<32:continue
            pairs=[(x,bank[x][0]) for x in rng.sample(pool,32)]
            task=dict(train=pairs[:20],audit=pairs[20:24],target=[x for x,y in pairs[24:]]+keys)
            answers=[int(test['output'][i][j]!=0) for i,j in map(targets.get,keys)]
            yield Path(name).stem,task,[y for x,y in pairs[24:]],answers,sum(len(set(v))>1 for v in bank.values())
