"""Sparse supervised plasticity through the native hybrid unit equations.

Spikes and spline segment selection are piecewise constant in differentiation.
Derivatives are exact within a smooth segment, not across its discontinuities.
"""
from math import exp, isfinite
from .core import require
from .population import Head, Population

EPOCHS = 6
ENCODER_RATE = .18
SPLINE_RATE = .24
HEAD_RATE = .08
WEIGHT_BOUND = 4.


def pack_unit(u):
    return [list(u.encoder), u.bias, [list(c) for c in u.curves]]


def load_unit(u, row):
    u.encoder=list(row[0]);u.bias=row[1];u.curves=[list(c) for c in row[2]]


def group_sizes(size):
    while size:
        n=min(37,size)
        if size-n==1:n-=1
        yield n
        size-=n


def peer_count(size,j):
    start=0
    for n in group_sizes(size):
        if start<=j<start+n:return min(8,n-1)
        start+=n
    raise ValueError('unit index')


def validate_unit(size,j,row):
    require(type(j) is int and 0<=j<size and type(row) is list and len(row)==3,
            'plastic unit entry')
    enc,bias,curves=row
    def scalar(v):return type(v) in (int,float) and isfinite(v) and abs(v)<=WEIGHT_BOUND
    require(type(enc) is list and len(enc)==6 and all(map(scalar,enc)) and scalar(bias)
            and type(curves) is list and len(curves)==peer_count(size,j)
            and all(type(c) is list and len(c)==5 and all(map(scalar,c)) for c in curves),
            'plastic parameter shape/bounds')


def dependencies(net,weights):
    outputs={j for j in weights if j!=len(net.units)}
    needed=outputs | {net.units[j].peers[e] for j in outputs for e in net.units[j].active}
    return outputs,needed


def forward(net,weights,x):
    """One sparse logit and native forward tapes; no target/label input."""
    width=len(net.units)
    outputs,needed=dependencies(net,weights)
    vec=net.vector(x)
    signals={j:net.units[j].encode(vec) for j in sorted(needed)}
    values={j:net.units[j].forward(signals,True) for j in sorted(outputs)}
    z=sum(w*(1. if j==width else values[j][0]) for j,w in weights.items())
    return z,vec,signals,values


def gradient(net,weights,x,y,plastic=True):
    """Gradient of .5*(logit-(2*y-1))**2, before bounded SGD.

    Encoder derivatives include the query path and every selected peer/key
    path, normalized attention, gate, local spline interpolation and LIF
    voltage. Spike threshold crossings have no continuous derivative.
    """
    z,vec,signals,values=forward(net,weights,x)
    residual=z-(2*y-1)
    width=len(net.units)
    gh={j:residual*(1. if j==width else values[j][0]) for j in weights}
    drives={};curves={}
    if plastic:
        for j,(h,(trace,_,_)) in values.items():
            u=net.units[j]
            q,_,_=signals[j]
            sig=1/(1+exp(-q));gate=q*sig
            norm=sum(w for _,_,_,w,_ in trace)
            context=sum(w*v for _,_,_,w,v in trace)/norm
            upstream=residual*weights[j]*(1-h*h)
            dq=1+.25*1.65+(sig+q*sig*(1-sig))*context
            for e,left,t,w,v in trace:
                p=u.peers[e];k,_,_=signals[p]
                alpha=w/norm
                dq+=gate*alpha*(v-context)*2*k
                curve=u.curves[e]
                dk=gate*alpha*(2*q*(v-context)+2*(curve[left+1]-curve[left]))
                drives[p]=drives.get(p,0.)+upstream*dk
                for knot,mix in ((left,1-t),(left+1,t)):
                    key=(j,e,knot)
                    curves[key]=curves.get(key,0.)+upstream*gate*alpha*mix
            drives[j]=drives.get(j,0.)+upstream*dq
    enc={}
    for j,d in drives.items():
        q=signals[j][0]
        local=d*(1-q*q)*(.18 if net.units[j].mask is not None else 1.)
        for k,v in enumerate((*vec,1.)):
            enc[j,k]=local*v
    return .5*residual*residual, gh,enc,curves


def bounded(v):
    require(isfinite(v),'nonfinite plastic parameter')
    return min(WEIGHT_BOUND,max(-WEIGHT_BOUND,v))


def update(net,head,rows,*,plastic):
    """Train only on authorized fitting rows, same epochs for both arms."""
    weights=head.weights
    for _ in range(EPOCHS):
        gh={};ge={};gc={}
        for x,y in rows:
            _,h,e,c=gradient(net,weights,x,y,plastic)
            for store,delta in ((gh,h),(ge,e),(gc,c)):
                for k,v in delta.items():store[k]=store.get(k,0.)+v
        n=len(rows)
        for j,v in gh.items():weights[j]=bounded(weights[j]-HEAD_RATE*v/n)
        if plastic:
            for (j,k),v in ge.items():
                u=net.units[j]
                if k==6:u.bias=bounded(u.bias-ENCODER_RATE*v/n)
                else:u.encoder[k]=bounded(u.encoder[k]-ENCODER_RATE*v/n)
            for (j,e,k),v in gc.items():
                u=net.units[j]
                u.curves[e][k]=bounded(u.curves[e][k]-SPLINE_RATE*v/n)
    # Match the original readout consistency criterion on fitting rows.
    consistent=all(abs(forward(net,weights,x)[0]-(2*y-1))<.75 for x,y in rows)
    return Head(head.width,tuple(weights.items()),consistent)


class Resident:
    """One live bank per foreground workspace executor. Durable overlay is authoritative."""
    def __init__(self):
        self.net=None;self.anchor=None;self.builds=0

    def get(self,memory,domain):
        from .core import fingerprint
        anchor=fingerprint([memory['size'],memory['weights']])
        if self.anchor!=anchor or self.net is None:
            self.net=Population(memory['size'],numeric=domain=='numbers')
            for j,row in memory['weights'].items():load_unit(self.net.units[int(j)],row)
            self.anchor=anchor;self.builds+=1
        self.net.numeric=domain=='numbers'
        return self.net

    def commit(self,memory):
        from .core import fingerprint
        self.anchor=fingerprint([memory['size'],memory['weights']])

    def invalidate(self):
        self.net=None;self.anchor=None
