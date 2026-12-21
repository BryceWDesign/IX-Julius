"""Paired worlds. Only the host has access to law names."""
from random import Random
from worlds18 import make as old

SEEDS=range(191000,191048)
LAWS=('stable','whole','half','parity','axis','joint','rare','irregular')


def make(seed):
    task,known,outer,h,t,law=old(seed)
    hidden=h+t
    a,b,c,d,e,f=Random(seed).sample(range(6),6)
    unusual=set(Random(seed+12345).sample(sorted(hidden),6))
    def label(x,name):
        if name in LAWS[:4]:return law(x,name)
        change={'axis':x[c],'joint':x[c]^x[e],'rare':x[c]&x[e]&x[b],
                'irregular':int(x in unusual)}[name]
        return law(x,'whole' if change else 'stable')
    return task,known,outer,hidden[:8],hidden[8:],label
