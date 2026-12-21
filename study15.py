"""Precommit each program, then refit each native reader once. No audit retries."""
from pathlib import Path
import sys,gzip
from julius.core import require,canonical,fingerprint
from julius.live import parents
from julius.adapt import Selector,compile_path,encode
from julius.reconstruct import INDEX
from study13 import fit
from worlds15 import SEEDS,suite,order

MODES=('adaptive','direct','single','last','reuse')
ARMS=MODES+('raw','tree','compiled')


def apply(task,path,compiled=False):
    if compiled:
        table=compile_path(path)
        def convert(x):return table[INDEX[x]]
    else:
        def convert(x):return encode(x,path)
    mapped={k:[(convert(x),y) for x,y in task[k]] for k in ('train','audit')}
    mapped['target']=[convert(x) for x in task['target']]
    return mapped


def trial(seed,shuffled,reverse):
    agents={k:Selector(k) for k in MODES}
    units=suite(seed)
    log=[]
    for j in order(seed,shuffled):
        cohorts,task,_,_=units[j]
        chosen={k:agents[k].decide(cohorts) for k in (MODES[::-1] if reverse else MODES)}
        seal=fingerprint(chosen)
        results={}
        for k in (ARMS[::-1] if reverse else ARMS):
            mode='adaptive' if k=='compiled' else k
            path=chosen[mode]['selected'] if mode in MODES else ()
            results[k]=fit(apply(task,path,k=='compiled'),(),tree=k=='tree')
        require(results['compiled']==results['adaptive'],'compiled replay')
        log.append(dict(index=j,decisions=chosen,seal=seal,results=results))
    return dict(seed=seed,shuffled=shuffled,log=log)


if __name__=='__main__':
    rev='--reverse' in sys.argv[4:]
    jobs=[(s,b) for s in SEEDS for b in (False,True)]
    with parents(sys.argv[2:4]) as paths:
        sys.path[:0]=[str(paths[k]) for k in ('zero','vincent')]
        data=[trial(s,b,rev) for s,b in (jobs[::-1] if rev else jobs)]
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(data[::-1] if rev else data),mtime=0))
