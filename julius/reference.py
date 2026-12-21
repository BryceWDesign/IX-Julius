"""Two paired snapshots through the same reporting channel."""
from .core import require,normalize
from .change import library


def select(rows,optimized=True):
    library(rows)
    choices=[q for q in range(6) if all(r[q] is not None for r in rows)]
    def cost(q):
        total=0
        for v in range(2):
            subset=[r[12:] for r in rows if r[q]==v]
            total+=len(subset)*sum(None in col or len(set(col))>1 for col in zip(*subset))
        return total
    if not choices:return None
    return min(choices,key=cost) if optimized else choices[0]


def compare(rows,q,reference_value,read):
    require(type(reference_value) is int and reference_value in (0,1),'reference')
    library(rows)
    if q is None:
        return dict(answer=[None]*8,source=None,world=None,trace=[])
    require(type(q) is int and 0<=q<6 and all(r[q] is not None for r in rows),'query')
    trace=[]
    for epoch in (0,1):
        a,b=read(epoch,q)
        require(all(type(v) is int and v in (0,1) for v in (a,b)),'readings')
        trace.append([a,b])
    offsets=[a^reference_value for a,b in trace]
    corrected=[pair[1]^offset for pair,offset in zip(trace,offsets)]
    flip=corrected[0]^corrected[1]
    surviving=[r for r in rows if r[q]==corrected[0]]
    answer=[]
    for i in range(12,20):
        values={r[i] for r in surviving}
        answer.append(next(iter(values))^flip if len(values)==1 and None not in values else None)
    return dict(source=offsets[0]^offsets[1],world=flip,answer=answer,trace=trace)
