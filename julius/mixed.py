"""Experimental source grammar allowing a different operator per demonstration."""
from itertools import product,combinations
from .adapt import validate
from .operation import index,evaluate
from .reconstruct import DOMAIN
from .core import require

OPS=('xor','and','or')


def apply(name,a,b):
    if name=='xor':return a^b
    if name=='and':return a&b
    if name=='or':return a|b
    raise ValueError('operator')


def options(t):
    rows=[]
    for name,i in product(OPS,range(6)):
        fixed={}
        for x,y in t:
            possible=[v for v in (0,1) if apply(name,v,x[i])==y]
            if not possible:break
            if len(possible)==1:fixed[x]=possible[0]
        else:rows.append((name,i,fixed))
    return rows


def infer(source):
    require(len(source)==3 and all(set(t)=={'train','audit'} for t in source),'schema')
    train=validate([t['train'] for t in source])
    audit=validate([t['audit'] for t in source])
    require(all({x for x,y in a}.isdisjoint(x for x,y in b) for a,b in zip(train,audit)),'overlap')
    rows=[options(t) for t in train]
    attempts=checks=0
    choices={}
    for hypothesis in product(*rows):
        attempts+=1
        union={}
        if any(union.setdefault(x,y)!=y for _,_,values in hypothesis for x,y in values.items()):continue
        for width in range(1,5):
            for cols in combinations(range(6),width):
                checks+=1
                table={}
                if any(table.setdefault(index(x,cols),y)!=y for x,y in union.items()):continue
                if len(table)!=2**width:continue
                op=dict(cols=cols,bits=tuple(table[j] for j in range(len(table))))
                signature=tuple(evaluate(op,x) for x in DOMAIN)
                controls=tuple((name,i) for name,i,_ in hypothesis)
                choices.setdefault((signature,controls),op)
    receipt=dict(attempts=attempts,projections=checks,distinct=len(choices))
    if len(choices)!=1:return dict(receipt,status='ambiguous' if choices else 'unsupported',op=None)
    (_,controls),op=next(iter(choices.items()))
    if not all(apply(name,evaluate(op,x),x[i])==y for group,(name,i) in zip(audit,controls) for x,y in group):
        return dict(receipt,status='audit_failed',op=None)
    return dict(receipt,status='accepted',op=op)
