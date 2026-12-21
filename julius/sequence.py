"""Experimental curriculum heuristic using training pairs one bit apart."""
from fractions import Fraction
from .core import require,normalize
from .growth import chain
from .reconstruct import transform
from itertools import combinations


def roughness(train):
    edges=changed=0
    for x,y in train:
        normalize('bits',x)
        require(type(y) is int and y in (0,1),'label')
    for (x,y),(u,v) in combinations(train,2):
        if sum(i!=j for i,j in zip(x,u))==1:
            edges+=1
            changed+=y!=v
    return Fraction(changed,edges) if edges else Fraction(1)


def infer(cohorts):
    require(len(cohorts)==6,'inventory')
    order=sorted(range(6),key=lambda i:roughness(cohorts[i]))
    return order,chain([cohorts[i] for i in order[:3]],[cohorts[i] for i in order[3:]])


def simple(train):
    for a,b in combinations(range(6),2):
        table={}
        for x,y in train:
            key=(x[a],x[b])
            if key in table and table[key]!=y:break
            table[key]=y
        else:return True
    return False
