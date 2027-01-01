"""Paired fresh-vs-persistent neural learning on labeled synthetic skill streams."""
import argparse,json
from itertools import product
from random import Random
from time import perf_counter
from julius.lifelong import clean,evolve,empty
from julius.neural_plasticity import Resident
from run_population import admission
from julius.bundled import infer


def cases():
    rng=Random(162014)
    bits=list(product((0,1),repeat=6));rng.shuffle(bits)
    nums=[]
    while len(nums)<54:
        x=tuple(rng.randrange(-6,7) for _ in range(6))
        if x not in nums:nums.append(x)
    functions={'bits-a':lambda x:(x[1]^x[3]) if x[0] else (x[2]&x[4]),
               'bits-b':lambda x:int(x[0]+x[2]+x[5]>=2),
               'numbers':lambda x:int(2*x[0]-x[2]+x[3]>=1)}
    for stage in range(3):
        for skill,domain,xs,n in [('bits-b' if stage==1 else 'bits-a','bits',bits,40),
                                  ('numbers','numbers',nums,10)]:
            fn=functions[skill]
            pairs=lambda rows:[[list(x),fn(x)] for x in rows]
            # The pinned binary protocol exhausts all 64 possible inputs.
            # Repeat one skill with its original partition and no new labels;
            # the numeric stream admits disjoint incoming fitting/guard rows.
            reserved=xs[-24:]
            train=xs[:40] if domain=='bits' else xs[stage*n:(stage+1)*n]
            q=dict(domain=domain,train=pairs(train),audit=pairs(reserved[:4]),
                   pool=pairs(reserved[4:-8]),targets=[list(x) for x in reserved[-8:]])
            yield stage,skill,q,[fn(x) for x in reserved[-8:]]


def metrics(scores,truth):
    if scores is None:return None
    pred=[None if p==.5 else int(p>=.5) for p in scores[-len(truth):]]
    return dict(correct=sum(a==b for a,b in zip(pred,truth,strict=True)),
                wrong=sum(a is not None and a!=b for a,b in zip(pred,truth,strict=True)),
                withheld=pred.count(None))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--size',type=int,default=22000)
    args=parser.parse_args()
    persistent=empty(args.size);resident=Resident()
    for stage,skill,q,truth in cases():
        req=clean(dict(id=f'{skill}-{stage}',skill=skill,kind='lifelong',request=q,size=args.size,groups=8))
        start=perf_counter()
        persistent,e=evolve(persistent,req,resident)
        time_persist=perf_counter()-start
        start=perf_counter()
        _,reset=evolve(empty(args.size),req,Resident())
        time_reset=perf_counter()-start
        base=infer(q);gate=admission(q,e,base);reset_gate=admission(q,reset,base)
        print(json.dumps(dict(stage=stage,skill=skill,request=q,truth=truth,persistent=e,reset=reset,
              resident_builds=resident.builds,persistent_seconds=time_persist,reset_seconds=time_reset,
              baseline=base,persistent_gate=gate,reset_gate=reset_gate,
              raw=dict(selected=metrics(e['scores'],truth),reset=metrics(reset['scores'],truth),
                       reference=metrics(e['reference_scores'],truth),head_only=metrics(e['head_only_scores'],truth),
                       attempted_plastic=metrics(e['plastic_scores'],truth),pre_fit=metrics(e['pre_fit_scores'],truth))),
              sort_keys=True),flush=True)

if __name__=='__main__':main()
