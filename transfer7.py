"""Independent follow-up. Reuse frozen plan and native trial with a new task factory."""
import sys,json,gzip
from pathlib import Path
from contextlib import contextmanager
import study7,score7
from julius.core import canonical,require
from julius.live import parents
from worlds7 import generate,LAYOUTS

SEEDS=range(72000,72010)

def task(seed,name):
    gate,layout=name.split('/')
    require(gate in ('and','or'),'gate')
    d,prior,truth=generate(seed,layout)
    first=dict(prior['source']+prior['validation'])
    def label(x,w):
        a=first[x[:3]]
        b=a^truth(x,'stable')
        return (a&b if gate=='and' else a|b)^truth(x,'stable')^truth(x,w)
    for field in ('train','audit'):
        d[field]=[[x,label(x,'stable')] for x,_ in d[field]]
    return d,prior,label

@contextmanager
def family(gate):
    # Scope configuration to one completed batch. Only evaluator globals change.
    saved=[(m,m.generate,m.LAYOUTS,m.SEEDS) for m in (study7,score7)]
    try:
        for m,*_ in saved:
            m.generate=task
            m.LAYOUTS=tuple(gate+'/'+l for l in LAYOUTS)
            m.SEEDS=SEEDS
        yield
    finally:
        for m,f,l,s in saved:m.generate,m.LAYOUTS,m.SEEDS=f,l,s

def summarize(data):
    require(set(data)=={'and','or'},'family inventory')
    results={}
    for gate in data:
        with family(gate):results[gate]=score7.report(data[gate])
    return results

if __name__=='__main__':
    data={}
    with parents(sys.argv[2:4]) as paths:
        for gate in ['and','or']:
            with family(gate):data[gate]=study7.run(paths,'--reverse' in sys.argv[4:])
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(data),mtime=0))
    print(json.dumps(summarize(score7.load(Path(sys.argv[1]).resolve())),indent=2,sort_keys=True))
