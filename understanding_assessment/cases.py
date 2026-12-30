"""Seeded post-implementation challenge generator. No imports from Julius."""
import random,json
from collections import Counter
def generate(seed):
    rng=random.Random(seed);public=[];keys={}
    def add(domain,family,index,examples,main,extra):
        ident=f'novel/{domain}/{family}/{index:02}'
        public.append(dict(id=ident,kind=domain,train=[[x,y] for x,y in examples],targets=[x for x,y in main],transfer=[x for x,y in extra]))
        keys[ident]=dict(family=family,expected=[y for x,y in main],transfer=[y for x,y in extra])
    for family in ('affine','modular','conditional','nested_abs','square_distance','clamp','gcd_offset','bitwise_xor','digit_sum'):
        for i in range(5):
            from math import gcd
            c=rng.choice((-3,-2,2,3));d=rng.choice((-5,-2,1,4,6));m=rng.choice((5,7,9))
            k=3 if family in ('conditional','square_distance','clamp') else 1 if family=='digit_sum' else 2
            def f(x):
                a=x[0];b=x[1] if len(x)>1 else 0;t=x[2] if len(x)>2 else 0
                if family=='affine':return c*a+b+d
                if family=='modular':return (a+c*b+d)%m
                if family=='conditional':return a+d if b>t else a*t-d
                if family=='nested_abs':return abs(a-b)+abs(a+c)
                if family=='square_distance':return (a-b)**2+t
                if family=='clamp':return min(max(a,b),t)
                if family=='gcd_offset':return gcd(a,b)+d
                if family=='bitwise_xor':return a^b
                return sum(int(z) for z in str(abs(a)))
            rows=[];seen=set()
            while len(rows)<25:
                x=tuple(rng.randint(-28,28) for _ in range(k))
                if x in seen:continue
                seen.add(x);rows.append((list(x),f(x)))
            add('numeric',family,i,rows[:15],rows[15:20],rows[20:])
    def blank(h,w,b=0):return [[b]*w for _ in range(h)]
    for family in ('object_extract','object_isolate','crop','holes','mirror','rotate_recolor','upscale','object_count','outline','neighborhood'):
        for i in range(5):
            c1,c2,c3=rng.sample(range(1,10),3);rows=[];seen=set()
            while len(rows)<9:
                h,w=rng.randint(6,10),rng.randint(6,10);g=blank(h,w)
                if family in ('object_extract','object_isolate','crop','object_count','outline'):
                    # Random disconnected rectangles of unequal size, one
                    # possibly on distant rows/columns; oracle uses placements.
                    a,b=rng.randint(0,1),rng.randint(0,1);hh,ww=rng.randint(2,3),rng.randint(2,3)
                    cells1=[(r,s) for r in range(a,a+hh) for s in range(b,b+ww)]
                    e,f=rng.randint(h-2,h-1),rng.randint(w-2,w-1)
                    cells2=[(e,f)]
                    for r,s in cells1:g[r][s]=c1
                    for r,s in cells2:g[r][s]=c2
                    if family=='object_count':
                        if rng.random()>.5:g[0][-1]=c3
                        count=2+(g[0][-1]==c3)
                        y=[[c3]*count]
                    elif family=='object_extract':y=[[c1]*ww for _ in range(hh)]
                    elif family=='object_isolate':
                        y=blank(h,w)
                        for r,s in cells1:y[r][s]=c1
                    elif family=='crop':
                        # Entire foreground envelope, including both objects.
                        bottom,maxcol=max(e,a+hh-1)+1,max(f,b+ww-1)+1
                        y=[r[b:maxcol] for r in g[a:bottom]]
                    else:
                        # Sparse L shape has an existing rectangular extent.
                        for r,s in cells1:
                            if r!=a and s!=b:g[r][s]=0
                        y=[r[:] for r in g]
                        for r,s in cells1:
                            if r in (a,a+hh-1) or s in (b,b+ww-1):y[r][s]=c1
                elif family=='holes':
                    a,b=rng.randint(0,1),rng.randint(0,1);u,v=rng.randint(a+3,h-1),rng.randint(b+3,w-1)
                    for r in range(a,u+1):
                        for s in range(b,v+1):
                            if r in (a,u) or s in (b,v):g[r][s]=c1
                    y=[r[:] for r in g]
                    for r in range(a+1,u):
                        for s in range(b+1,v):y[r][s]=c3
                else:
                    h,w=rng.randint(2,6),rng.randint(2,6)
                    g=[[rng.choice([0,c1,c2]) for _ in range(w)] for _ in range(h)]
                    if family=='mirror':y=[r+r[::-1] for r in g]
                    elif family=='rotate_recolor':
                        y=[[c3 if g[h-1-r][s]==c1 else g[h-1-r][s] for r in range(h)] for s in range(w)]
                    elif family=='upscale':y=[[v for v in r for _ in (0,1)] for r in g for _ in (0,1)]
                    else:y=[[sum(g[r][s] for r in range(max(0,i-1),min(h,i+2)) for s in range(max(0,j-1),min(w,j+2)))%10 for j in range(w)] for i in range(h)]
                key=json.dumps(g)
                if key in seen:continue
                seen.add(key);rows.append((g,y))
            add('grid',family,i,rows[:4],rows[4:7],rows[7:])
    # Relational oracles implemented as set joins independently of learner.
    for family in ('inverse','two_hop','three_hop','shared_neighbor','intersection','not_path','degree'):
        for i in range(5):
            rel=[f'p{rng.randrange(10**7):07}' for _ in range(3)];rows=[];counts=Counter()
            while len(rows)<24:
                # Completely fresh names on each example prevent memorizing entities.
                n=6;nodes=[f'e{rng.randrange(10**10):010}' for _ in range(n)]
                mats=[{(a,b) for a in nodes for b in nodes if a!=b and rng.random()<.24} for _ in rel]
                a,b=rng.sample(nodes,2)
                R,S,T=mats
                two=any((a,z) in R and (z,b) in S for z in nodes)
                if family=='inverse':y=(b,a) in R
                elif family=='two_hop':y=two
                elif family=='three_hop':y=any((a,z) in R and (z,w) in S and (w,b) in T for z in nodes for w in nodes)
                elif family=='shared_neighbor':y=any((a,z) in R and (b,z) in S for z in nodes)
                elif family=='intersection':y=(a,b) in R and (a,b) in S
                elif family=='not_path':y=not two
                else:y=sum((a,z) in R for z in nodes)>=2
                # Balanced positive and negative evidence, including transfer.
                if counts[y]>=12:continue
                counts[y]+=1
                facts=[[r,a,b] for r,mat in zip(rel,mats) for a,b in sorted(mat)];rng.shuffle(facts)
                rows.append(({'facts':facts,'query':[a,b]},bool(y)))
            # Ensure each partition has six positive and six negative demos
            # and balanced new targets, independent from predictions.
            pos=[r for r in rows if r[1]];neg=[r for r in rows if not r[1]]
            train=pos[:7]+neg[:7];rng.shuffle(train);main=pos[7:10]+neg[7:10];rng.shuffle(main)
            extra=pos[10:]+neg[10:];rng.shuffle(extra)
            add('relational',family,i,train,main,extra)
    def chat(family,index,messages,answer=None,status='recorded'):
        ident=f'novel/dialogue/{family}/{index:02}';public.append(dict(id=ident,kind='dialogue',messages=messages))
        keys[ident]=dict(family=family,answer=answer,status=status)
    for i in range(5):
        a,b,c=[f'x{rng.randrange(10**6)}' for _ in range(3)];u=f'n{rng.randrange(10**6)}'
        chat('category',i,[f'Understand: Every {a} is a {b}. Every {b} is a {c}.',f'Understand: {u} is a {a}.',f'Understand: Is {u} a {c}?'],True)
        chat('exclusion',i,[f'If every {a} is a {b} and no {b} is a {c}, can a {a} be a {c}?'],False)
        chat('time',i,[f'{a} happens before {b}. {b} occurs before {c}. Does {c} happen before {a}?'],False)
        chat('space',i,[f'{a} is east of {b}. {b} is north of {c}. Which direction is {a} from {c}?'],'northeast')
        chat('unknown',i,[f'Understand: {a} is a {b}. Is {a} a {c}?'],None,'unknown')
        chat('conflict',i,[f'Understand: {a} is a {b}. {a} is not a {b}. Is {a} a {b}?'],None,'disputed')
    return public,keys

if __name__=='__main__':
    import sys
    p,k=generate(int(sys.argv[1]));print(len(p),len(k))
