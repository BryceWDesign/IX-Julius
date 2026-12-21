"""Infer a shared Boolean feature from source tasks. No dynamic code execution."""
from itertools import combinations,product
from .core import require,normalize,canonical,fingerprint
from .reconstruct import DOMAIN,INDEX
from .adapt import Selector,validate


def index(x,cols):
    result=0
    for i in cols:result=result*2+x[i]
    return result


def evaluate(op,x):
    return op['bits'][index(normalize('bits',x),op['cols'])]


def discover(source):
    require(len(source)==3 and all(set(t)=={'train','audit'} for t in source),'source schema')
    train=validate([t['train'] for t in source])
    audit=validate([t['audit'] for t in source])
    require(all({x for x,y in a}.isdisjoint(x for x,y in b) for a,b in zip(train,audit)),'audit overlap')
    # Each task may XOR the unknown feature with one unknown input.
    pools={}
    checked=0
    for controls in product(range(6),repeat=3):
        observations={}
        coherent=True
        for group,q in zip(train,controls):
            for x,y in group:
                v=y^x[q]
                if observations.setdefault(x,v)!=v:
                    coherent=False
                    break
            if not coherent:break
        if not coherent:continue
        for width in range(1,5):
            for cols in combinations(range(6),width):
                checked+=1
                cells={}
                for x,v in observations.items():
                    key=index(x,cols)
                    if cells.setdefault(key,v)!=v:break
                else:
                    if len(cells)==2**width:
                        bits=tuple(cells[i] for i in range(len(cells)))
                        op=dict(cols=cols,bits=bits)
                        meaning=tuple(evaluate(op,x) for x in DOMAIN)
                        pools.setdefault(meaning,(op,controls))
    receipt=dict(proposals=216,projections=checked,distinct=len(pools))
    if len(pools)!=1:return None,dict(receipt,status='ambiguous' if pools else 'unsupported')
    op,controls=next(iter(pools.values()))
    if not all(evaluate(op,x)^x[q]==y for group,q in zip(audit,controls) for x,y in group):
        return None,dict(receipt,status='audit_failed')
    return op,dict(receipt,status='accepted')


def decide(source):
    baseline=Selector('direct').decide([t['train'] for t in source])
    op=None
    receipt=dict(status='existing',proposals=0,projections=0)
    if baseline['action']=='fallback':
        op,receipt=discover(source)
    return dict(op=op,search=receipt,base=baseline,origin=fingerprint(source))


class Operation:
    def __init__(self,op):
        require(type(op) is dict and set(op)=={'cols','bits'},'schema')
        cols,bits=tuple(op['cols']),tuple(op['bits'])
        require(1<=len(cols)<=4 and all(type(i) is int and 0<=i<6 for i in cols)
                and tuple(sorted(set(cols)))==cols,'columns')
        require(len(bits)==2**len(cols) and all(type(i) is int and i in (0,1) for i in bits),'bits')
        self._op=dict(cols=cols,bits=bits)
        self.key=fingerprint(self._op)
        self.active=True

    def __call__(self,x):
        require(self.active,'withdrawn')
        return evaluate(self._op,x)

    def remove(self):self.active=False

    def restore(self,op):
        require(fingerprint(op)==self.key,'changed operation')
        self.active=True

    def compile(self):return tuple(self(x) for x in DOMAIN)
