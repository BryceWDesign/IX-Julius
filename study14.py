"""Freeze every source-derived program before fitting any transfer task."""
import sys,gzip
from pathlib import Path
from julius.core import require,canonical,fingerprint,ContractError
from julius.growth import chain,best,Capability
from julius.reconstruct import transform,INDEX
from julius.live import parents
from study13 import fit
from worlds14 import SEEDS,suite

ARMS=('raw','tree','single','direct','mixed','pooled','pooled2','parent','removed',
      'sham','reverse','chain','restored','compiled')


def learn(sources):
    a,b=[[t['train'] for t in block] for block in sources]
    return dict(chain=chain(a,b),direct=chain(b,b),mixed=chain([a[0],b[0],a[1]],[b[1],a[2],b[2]]),
                pooled=chain(a+b,a+b))


def programs(records,other):
    def pair(k):
        return Capability(records[k]).program()
    cap=Capability(records['chain'])
    a,b=cap.program()
    table=cap.compile()
    cap.remove()
    try:cap.program()
    except ContractError:pass
    else:raise AssertionError('unavailable parent')
    removed=cap.ablate()
    cap.restore(records['chain']['parent'])
    return dict(raw=((),()),tree=((),()),single=(pair('direct')[0],()),direct=pair('direct'),
                mixed=pair('mixed'),pooled=(pair('pooled')[0],()),pooled2=pair('pooled'),
                parent=(a,()),removed=removed,sham=(Capability(other['chain']).program()[0],b),
                reverse=(b,a),chain=(a,b),restored=cap.program(),compiled=table)


def apply(task,program,compiled=False):
    if compiled:
        def encode(x):return program[INDEX[x]]
        code=()
    else:
        def encode(x):return transform(x,program[0])
        code=program[1]
    mapped={k:[(encode(x),y) for x,y in task[k]] for k in ('train','audit')}
    if 'target' in task:mapped['target']=[encode(x) for x in task['target']]
    return mapped,code


def run(reverse):
    seeds=list(SEEDS)
    order=seeds[::-1] if reverse else seeds
    bank={s:learn(suite(s)[0]) for s in order}
    out=[]
    for s in order:
        source,tasks,_=suite(s)
        record=bank[s]
        codes=programs(record,bank[seeds[(seeds.index(s)+1)%len(seeds)]])
        seal=fingerprint([source,record,codes])
        results=[]
        for task in (tasks[::-1] if reverse else tasks):
            arms={k:fit(*apply(task,codes[k],k=='compiled'),tree=k=='tree')
                  for k in (ARMS[::-1] if reverse else ARMS)}
            require(arms['chain']==arms['restored']==arms['compiled'],'restoration')
            results.append(arms)
        out.append(dict(seed=s,learned=record,seal=seal,tests=results[::-1] if reverse else results))
    return out[::-1] if reverse else out

if __name__=='__main__':
    with parents(sys.argv[2:4]) as paths:
        sys.path[:0]=[str(paths[k]) for k in ('zero','vincent')]
        rows=run('--reverse' in sys.argv[4:])
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(rows),mtime=0))
