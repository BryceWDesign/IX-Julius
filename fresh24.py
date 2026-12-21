from collections import Counter,defaultdict
from julius.curiosity import select
from julius.core import require
from study24 import world,FAMILIES
import json


def study():
    stats=defaultdict(Counter)
    for seed in range(242000,242032):
        for family in FAMILIES[:6]:
            rows,target,law=world(seed,family)
            for noisy in range(2 if family in FAMILIES[:4] else 1):
                start=list(rows)
                if noisy:
                    i=seed%len(rows)
                    x,y=start[i]
                    start[i]=(x,1-y)
                profile=('noisy' if noisy else 'clean') if family in FAMILIES[:4] else family
                for method in ('split','directed'):
                    for tol in (0,1):
                        obs=list(start)
                        for j in range(5):
                            d=select(obs,target,method=method if j<4 else 'none',tolerate=tol)
                            q=d['question']
                            if q is None:break
                            require(q not in target and q not in dict(obs),'probe')
                            obs.append((q,law(q)))
                        h=d['answers'].count(None)
                        w=sum(a is not None and a!=law(x) for x,a in zip(target,d['answers'],strict=True))
                        stats[f'{profile}/{method}/{tol}'].update(correct=16-h-w,held=h,wrong=w,questions=j,
                                                              loss4=24*w+4*h+j)
    return stats


if __name__=='__main__':print(json.dumps(study(),sort_keys=True,indent=2))
