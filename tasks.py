"""Evaluator only. Cases sharing a seed deliberately share the input partition."""
import itertools, random

def binary(seed):
    rng=random.Random(seed)
    ids=rng.sample(range(6),6)
    key=rng.randrange(8)
    xs=list(itertools.product((0,1),repeat=6))
    rng.shuffle(xs)
    def hidden(x):return sum(x[j]<<i for i,j in enumerate(ids[:3]))==key
    a=[x for x in xs if hidden(x)]
    b=[x for x in xs if not hidden(x)]
    pool=b[44:54]+a[:2]
    targets=b[54:]+a[2:]
    rng.shuffle(pool)
    rng.shuffle(targets)
    def laws(x):
        i,j,k,l,m,n=[x[t] for t in ids]
        base=i^l
        return dict(xor=base,one_flip=base^int(x==targets[0]),triple=base^int(hidden(x)),
                    double_gate=(i&j)^(l&m),switch=j if i else n,odd=sum(x)%2)
    return b[:40],b[40:44],pool,targets,laws

def numbers(seed):
    rng=random.Random(seed)
    xs=[]
    for i in range(34):
        while True:
            n=rng.randint(2,5) if i<26 else rng.randint(6,8)
            x=tuple(rng.randint(-5,5) for _ in range(n))
            if x not in xs:
                xs.append(x)
                break
    pool=xs[14:24]+xs[26:28]
    targets=xs[24:26]+xs[28:]
    rng.shuffle(pool)
    rng.shuffle(targets)
    def laws(x):
        s=sum(x)
        return dict(total=s,changed=s if len(x)<6 else -s+1,distinct=len(set(x)),
                    endpoints=x[0]*x[-1],offset=max(x)-min(x)+2,ascending=sum(a<b for a,b in zip(x,x[1:])))
    return xs[:10],xs[10:14],pool,targets,laws

def grids(seed):
    rng=random.Random(seed)
    xs=[]
    for i in range(13):
        while True:
            h=rng.randint(3,5) if i<10 else 6
            w=rng.randint(3,5)
            x=tuple(tuple(rng.choice([0,0,0,1,2,3]) for _ in range(w)) for _ in range(h))
            if x not in xs and x!=x[::-1]:
                xs.append(x)
                break
    pool=xs[6:9]+xs[10:11]
    target=xs[9:10]+xs[11:]
    rng.shuffle(pool)
    rng.shuffle(target)
    def laws(x):
        return dict(flip=x[::-1],height_change=x[::-1] if len(x)<6 else x,
            turn=tuple(zip(*x[::-1])),swap=tuple(tuple({1:2,2:1}.get(v,v) for v in r) for r in x),
            top=tuple(x[0] for _ in x))
    return xs[:5],xs[5:6],pool,target,laws

def tasks():
    for domain,gen,n,first in [('bits',binary,16,31000),('numbers',numbers,12,32000),('grids',grids,10,33000)]:
        for seed in range(first,first+n):
            train,audit,pool,target,fn=gen(seed)
            q=audit+pool+target
            random.Random(seed+777).shuffle(q)
            for family in fn(train[0]):
                yield dict(domain=domain,seed=seed,family=family,train=train,inputs=q,
                    audit=list(map(q.index,audit)),pool=list(map(q.index,pool)),target=list(map(q.index,target)),
                    training=[fn(x)[family] for x in train],labels=[fn(x)[family] for x in q])
