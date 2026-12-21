"""Separate post-hoc source-only study. No native forecast claim."""
import json
from random import Random
from collections import Counter
from julius.evidence import resolve
from julius.similarity import nearby

TYPES=('precise','ordinary','copies','distorted','common')

def sample(seed,mode):
    rng=Random(seed)
    true=[rng.randrange(2) for _ in range(25)]
    def noisy(values,n):
        return [v^int(rng.randrange(n)==0) for v in values]
    streams=[noisy(true,50 if mode=='precise' else 8) for _ in range(5)]
    if mode in ('copies','distorted'):
        bad=[1-v for v in noisy(true,8)]
        for j in range(3):
            streams[j]=bad.copy()
            for k in rng.sample(range(24),1 if mode=='copies' else 3):streams[j][k]^=1
    if mode=='common':
        for v in streams:v[-1]^=1
    rng.shuffle(streams)
    return [dict(id=str(i),origins=[str(i)],past=v[:-1],value=v[-1]) for i,v in enumerate(streams)],true[-1]

def run():
    out={}
    for mode in TYPES:
        scores={k:Counter(correct=0,wrong=0,held=0) for k in ['majority','history','nearby']}
        for s in range(92000,92512):
            reports,y=sample(s,mode)
            for k,c in scores.items():
                value=(nearby(reports) if k=='nearby' else resolve(reports,k))['value']
                c['held' if value is None else 'correct' if value==y else 'wrong']+=1
        out[mode]=scores
    return out

if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
