"""Cross-domain live regression on held-out instances and added task families."""
import sys,gzip
from pathlib import Path
from random import Random
from concurrent.futures import ThreadPoolExecutor
from tasks import binary,numbers,grids
from julius.live import parents
from julius.core import canonical
from campaign import evaluate

EXTRA={'bits':{'majority':lambda x:int(sum(x[:3])>=2),'pair_or':lambda x:x[1]|x[4]},
       'numbers':{'span':lambda x:max(x)-min(x),'sign_count':lambda x:sum(v<0 for v in x)},
       'grids':{'transpose':lambda x:tuple(zip(*x)),'shift':lambda x:tuple(r[1:]+r[:1] for r in x)}}


def cases():
    for j,(domain,gen) in enumerate(zip(EXTRA,(binary,numbers,grids))):
        for seed in range(201000+100*j,201006+100*j):
            train,audit,pool,target,fn=gen(seed)
            q=audit+pool+target
            Random(seed+777).shuffle(q)
            def labels(x):
                return dict(fn(x),**{k:f(x) for k,f in EXTRA[domain].items()})
            for family in labels(train[0]):
                yield dict(domain=domain,seed=seed,family=family,train=train,inputs=q,
                           audit=list(map(q.index,audit)),pool=list(map(q.index,pool)),
                           target=list(map(q.index,target)),training=[labels(x)[family] for x in train],
                           labels=[labels(x)[family] for x in q])


if __name__=='__main__':
    rev='--reverse' in sys.argv[4:]
    jobs=list(enumerate(cases()))
    if rev:jobs.reverse()
    with parents(sys.argv[2:4]) as paths,ThreadPoolExecutor(3) as pool:
        rows=list(pool.map(lambda pair:evaluate(*pair,paths,rev),jobs))
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(rows),mtime=0))
