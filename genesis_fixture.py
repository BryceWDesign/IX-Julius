"""Independent synthetic local laboratory. Labels are generated before learner runs."""
from random import Random
from julius.curiosity import DOMAIN


def fixture(seed, count=8):
    rng = Random(seed)
    sources = {}
    # Families are author-specified experimental environments, not learner topics.
    # Every episode uses different coefficients/coordinates/random partitions.
    for j in range(count):
        axes = rng.sample(range(6), 4)
        weights = [rng.choice((-1,1)) for _ in range(6)]
        mask = rng.sample(range(6), rng.choice((4,5,6)))
        offset = rng.randrange(2)
        kind = j % 4
        if kind == 0:
            f = lambda x: (sum(x[i] for i in mask)+offset)%2
        elif kind == 1:
            f = lambda x: int(sum(w*v for w,v in zip(weights,x))>=sum(weights)//2)
        elif kind == 2:
            f = lambda x: int(sum(x[i] for i in axes)>=2)
        else:
            # Compositional parity: conjunction of two disjoint parity relations.
            f = lambda x: int((x[0]^x[1]^x[2]) and (x[3]^x[4]^x[5]))
        points = list(DOMAIN)
        rng.shuffle(points)
        rows = [[list(x),f(x)] for x in points]
        sources[f'lab-{j:02d}'] = dict(known=rows[:6], pool=rows[6:38],
                                    audit=rows[38:48], holdout=rows[48:])
    return {'sources': sources}


if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser()
    p.add_argument('--seed',type=int,default=20261229)
    p.add_argument('--count',type=int,default=8)
    args=p.parse_args()
    print(json.dumps(fixture(args.seed,args.count),indent=2))
