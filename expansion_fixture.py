"""Independent synthetic curricula; oracle functions are not passed to the learner."""
import argparse
import json
from random import Random
from pathlib import Path


def distance(x):return abs(x[0]-x[1])
def squared(x):return (x[0]-x[1])**2
def rotate(x):return [list(row) for row in zip(*x[::-1])]
def replace(x,a,b):return [[b if v==a else v for v in r] for r in x]
def flip(x):return [r[::-1] for r in x]
def motif(x):return replace(rotate(x),1,3)
def motif2(x):return replace(motif(x),2,4)
def second_motif(x):return flip(motif2(x))


def generate(seed):
    rng=Random(seed)
    def numeric(name,arity,oracle,n=14,m=10):
        seen=set()
        def rows(count,span):
            result=[]
            while len(result)<count:
                x=tuple(rng.randint(-span,span) for _ in range(arity))
                if x in seen:continue
                seen.add(x);result.append([list(x),oracle(x)])
            return result
        return dict(id=name,kind='numeric',train=rows(n,8),test=rows(m,21))
    def grid(name,oracle,n=8,m=8):
        seen=set()
        def rows(count,shapes):
            result=[]
            while len(result)<count:
                h,w=rng.choice(shapes)
                x=[[rng.randrange(5) for _ in range(w)] for _ in range(h)]
                key=tuple(map(tuple,x))
                if key in seen:continue
                seen.add(key);result.append([x,oracle(x)])
            return result
        return dict(id=name,kind='grid',train=rows(n,((2,3),(3,2),(3,3),(4,3))),
                    test=rows(m,((2,4),(4,2),(4,4),(5,3))))
    return {'schema':1,'rounds':[
        {'id':'first','discover':[numeric('discover-distance',2,distance),grid('discover-motif',motif)],
         'gate':[numeric('gate-square-distance',2,squared),numeric('gate-distance-offset',3,lambda x:distance(x)+x[2]),
                 grid('gate-motif-color',motif2)]},
        {'id':'second','discover':[numeric('discover-square-distance',2,squared),grid('discover-motif2',motif2)],
         'gate':[numeric('gate-square-offset',3,lambda x:squared(x)+x[2]),
                 grid('gate-motif2-reflection-color',lambda x:replace(second_motif(x),0,2))]},
        {'id':'negative-control','discover':[numeric('discover-abs-sum',2,lambda x:abs(x[0]+x[1]))],
         'gate':[numeric('gate-native-add',2,lambda x:x[0]+x[1])]}],
        'holdout':[
            numeric('held-distance-scale',2,lambda x:2*distance(x)),
            numeric('held-distance-difference',3,lambda x:distance(x)-x[2]),
            numeric('held-square-increment',2,lambda x:squared(x)+1),
            numeric('held-square-scale',2,lambda x:2*squared(x)),
            numeric('held-square-third',3,lambda x:squared(x)-x[2]),
            grid('held-motif5',lambda x:replace(motif(x),0,2)),
            grid('held-motif2-flip',lambda x:replace(motif2(flip(x)),0,4)),
            grid('held-motif2-transpose',lambda x:replace([list(r) for r in zip(*motif2(x))],0,3)),
            numeric('held-native',2,lambda x:x[0]+x[1]),
            # A deliberately out-of-grammar function; abstention is important.
            numeric('held-unsupported',2,lambda x: (x[0]%5)*7+(x[1]%3))]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seed',type=int,default=61301)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    data=json.dumps(generate(a.seed),indent=2,sort_keys=True)+'\n'
    if a.out:a.out.write_text(data,encoding='utf8')
    else:print(data,end='')


if __name__=='__main__':main()
