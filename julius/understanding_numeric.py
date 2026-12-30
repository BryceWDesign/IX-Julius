"""Bounded, data-only compositional integer induction.

Semantic vectors include demonstration and unlabeled target inputs. The search
retains evidence-consistent hypotheses rather than interpreting generated code.
"""
from math import gcd
from itertools import product,combinations_with_replacement
MAX_VALUE=10**9
UNARY=('abs','neg','square','sign')
BINARY=('add','sub','mul','min','max','mod','floordiv','gcd')
COMM={'add','mul','min','max','gcd'}
COMPARE=('lt','le','eq','ne')


def op1(op,x):
    if x is None:return None
    y=abs(x) if op=='abs' else -x if op=='neg' else x*x if op=='square' else (x>0)-(x<0)
    return y if abs(y)<=MAX_VALUE else None


def op2(op,x,y):
    if x is None or y is None:return None
    if op=='add':z=x+y
    elif op=='sub':z=x-y
    elif op=='mul':z=x*y
    elif op=='min':z=min(x,y)
    elif op=='max':z=max(x,y)
    elif op=='mod':z=x%y if y else None
    elif op=='floordiv':z=x//y if y else None
    elif op=='gcd':z=gcd(x,y)
    else:raise ValueError('numeric operator')
    return z if z is not None and abs(z)<=MAX_VALUE else None


def compare(op,x,y):
    if x is None or y is None:return None
    return x<y if op=='lt' else x<=y if op=='le' else x==y if op=='eq' else x!=y


def evaluate(p,x,depth=0):
    if depth>12 or not isinstance(p,(tuple,list)) or not p:raise ValueError('numeric expression')
    k=p[0]
    if k=='var' and len(p)==2 and type(p[1]) is int and 0<=p[1]<len(x):return x[p[1]]
    if k=='const' and len(p)==2 and type(p[1]) is int and abs(p[1])<=MAX_VALUE:return p[1]
    if k in UNARY and len(p)==2:return op1(k,evaluate(p[1],x,depth+1))
    if k in BINARY and len(p)==3:return op2(k,evaluate(p[1],x,depth+1),evaluate(p[2],x,depth+1))
    if k=='if' and len(p)==6 and p[1] in COMPARE:
        c=compare(p[1],evaluate(p[2],x,depth+1),evaluate(p[3],x,depth+1))
        return None if c is None else evaluate(p[4 if c else 5],x,depth+1)
    if k=='acquired' and len(p)==3:
        from .asc_models import evaluate as old_evaluate
        from .expansion_programs import validate
        args=[evaluate(q,x,depth+1) for q in p[2]]
        if not 1<=len(args)<=3 or any(q is None for q in args):return None
        old=validate('numeric',p[1],len(args))
        y=old_evaluate('numeric',old,args)
        return y if type(y) is int and abs(y)<=MAX_VALUE else None
    raise ValueError('numeric expression operator/arity')


def search(rows,targets,library,budget):
    xs=[x for x,_ in rows]+list(targets);ys=tuple(y for _,y in rows);n=len(rows);arity=len(xs[0])
    seen={};levels={};solutions=[];attempts=0;best=None;stopped=False
    def push(p,v,c):
        nonlocal attempts,best,stopped
        if attempts>=budget:stopped=True;return False
        attempts+=1
        if any(x is None for x in v[:n]):return True
        v=tuple(v)
        # Keep one minimal program per distinct vector on all visible inputs.
        if v in seen and seen[v][0]<=c:
            if v[:n]==ys and c==best:solutions.append(p)
            return True
        seen[v]=(c,p);levels.setdefault(c,[]).append((p,v,c))
        def match(q,cost):
            nonlocal best
            if best is None or cost<best:best=cost;solutions.clear()
            if cost==best:solutions.append(q)
        if v[:n]==ys:match(p,c)
        # Learn an exact affine calibration of a latent expression from its
        # demonstration values. This is inferred, not a fixed output constant.
        elif attempts<budget and len(set(v[:n]))>1:
            attempts+=1
            j=next(i for i in range(1,n) if v[i]!=v[0])
            dv=v[j]-v[0];dy=ys[j]-ys[0]
            if dy%dv==0:
                m=dy//dv;b=ys[0]-m*v[0]
                if m and abs(m)<=10000 and abs(b)<=MAX_VALUE and all(m*a+b==y for a,y in zip(v[:n],ys)):
                    q=p if m==1 else ('mul',('const',m),p);cost=c+(0 if m==1 else 2)
                    if b:q=('add',q,('const',b));cost+=2
                    match(q,cost)
        return True
    def unary(entry,op,c):
        p,v,_=entry;return push((op,p),tuple(op1(op,a) for a in v),c)
    def binary(a,b,op,c):
        p,v,_=a;q,w,_=b
        return push((op,p,q),tuple(op2(op,i,j) for i,j in zip(v,w)),c)
    atoms=[(('var',i),tuple(x[i] for x in xs),1) for i in range(arity)]
    atoms += [(('const',c),(c,)*len(xs),1) for c in (-3,-2,-1,0,1,2,3,4,5,7,10)]
    for p,v,c in atoms:push(p,v,c)
    # Inverse constraints: infer a modular affine expression from examples.
    # This does not assume a task identity; all coefficients and the residue
    # offset must satisfy every example. Only small finite integer domains.
    if min(ys)>=0 and max(ys)<=9 and len(set(ys))>1:
        start=attempts
        for mod in range(max(2,max(ys)+1),12):
            for co in product(range(-3,4),repeat=arity):
                if attempts-start>=2500 or attempts>=budget:break
                attempts+=1
                if not any(co):continue
                b=(ys[0]-sum(c*a for c,a in zip(co,xs[0])))%mod
                if b>mod//2:b-=mod
                if not all((sum(c*a for c,a in zip(co,x))+b)%mod==y for x,y in rows):continue
                terms=[('var',i) if c==1 else ('neg',('var',i)) if c==-1 else ('mul',('const',c),('var',i)) for i,c in enumerate(co) if c]
                q=terms[0]
                for t in terms[1:]:q=('add',q,t)
                if b:q=('add',q,('const',b))
                q=('mod',q,('const',mod))
                cost=2+sum(1 if c==1 else 2 if c==-1 else 3 for c in co if c)+len(terms)-1+2*bool(b)
                push(q,tuple(evaluate(q,x) for x in xs),cost)
            if attempts-start>=2500 or attempts>=budget:break
    # Acquired macros are data abstractions only, validated by their original gate.
    # Their cost is an explicit reuse prior, not a claim of equal search compute.
    for m in library:
        if m['kind']!='numeric':continue
        for args in product(range(arity),repeat=m['arity']):
            p=('acquired',m['program'],tuple(('var',a) for a in args))
            push(p,tuple(evaluate(p,x) for x in xs),2)
            if stopped:break
    # Search complete cost bands as far as the budget allows. Bias expansion
    # only by demonstration error when bounding an oversized semantic frontier.
    frontier_pruned=False;completed=1
    def rank(e):
        p,v,c=e
        return (sum(a!=b for a,b in zip(v[:n],ys)),sum(min(10000,abs(a-b)) for a,b in zip(v[:n],ys)),repr(p))
    def layer(c,cap):
        nonlocal frontier_pruned
        data=levels.get(c,[])
        if len(data)>cap:frontier_pruned=True;return sorted(data,key=rank)[:cap]
        return data
    # Reserve part of the candidate budget for conditional induction.
    total_budget=budget;arithmetic_limit=max(20,int(budget*.55))
    for c in range(2,8):
        if best is not None and c>best:break
        if attempts>=arithmetic_limit:break
        interrupted=False
        band_end=min(arithmetic_limit,attempts+max(2000,(arithmetic_limit-attempts)//(8-c)))
        for a in layer(c-1,90):
            for op in UNARY:
                if attempts>=band_end:interrupted=True;break
                unary(a,op,c)
            if interrupted:break
        partitions=list(range(1,c-1))
        for idx,a_cost in enumerate(partitions):
            if attempts>=band_end:interrupted=True;break
            b_cost=c-a_cost-1
            part_end=min(band_end,attempts+max(100,(band_end-attempts)//(len(partitions)-idx)))
            aa=sorted(layer(a_cost,45 if c>=5 else 160),key=rank)
            bb=sorted(layer(b_cost,45 if c>=5 else 160),key=rank)
            pairs=((aa[i],bb[j]) for d in range(len(aa)+len(bb)-1) for i in range(max(0,d-len(bb)+1),min(len(aa),d+1)) for j in (d-i,))
            for a,b in pairs:
                if attempts>=part_end:interrupted=True;break
                for op in BINARY:
                    if op in COMM and repr(a[0])>repr(b[0]):continue
                    if attempts>=part_end:interrupted=True;break
                    binary(a,b,op,c)
        if not interrupted:completed=c
        else:frontier_pruned=True
    # Inverse decomposition: derive residual demonstration vectors and
    # retrieve matching features instead of blindly enumerating all pairs.
    pool=[(p,v,c) for v,(c,p) in seen.items()]
    pool=sorted(pool,key=lambda e:(e[2],rank(e)))[:1600]
    by_train={}
    for p,v,c in pool:
        key=v[:n]
        if key not in by_train or c<by_train[key][0][2]:by_train[key]=[(p,v,c)]
        elif c==by_train[key][0][2]:by_train[key].append((p,v,c))
    residual_limit=min(total_budget,int(total_budget*.68))
    for p,v,c in pool:
        if attempts>=residual_limit:break
        for op,key in (('add',tuple(y-a for y,a in zip(ys,v))),('sub',tuple(a-y for y,a in zip(ys,v)))):
            attempts+=1
            for q,w,d in by_train.get(key,[]):
                if best is None or c+d+1<=best:push((op,p,q),tuple(op2(op,a,b) for a,b in zip(v,w)),c+d+1)
    # Conditional induction: select a partition from typed comparisons, then
    # infer branch expressions by calibrating low-cost latent features on each
    # subset. A branch must have at least three distinct demonstrations.
    if best is None or best>=5:
        cond_atoms=layer(1,32)
        partitions={}
        for a,b in product(cond_atoms,repeat=2):
            for op in COMPARE:
                if attempts>=total_budget:stopped=True;break
                attempts+=1
                v=tuple(compare(op,i,j) for i,j in zip(a[1],b[1]))
                tr=v[:n]
                if sum(tr)<3 or n-sum(tr)<3:continue
                if not any(v):continue
                cost=a[2]+b[2]+1
                prior=(sum(z[0][0]!='var' for z in (a,b)),op not in ('lt','le'),-min(sum(tr),n-sum(tr)))
                if v not in partitions or prior<partitions[v][0]:
                    partitions[v]=(prior,cost,op,a[0],b[0])
            if stopped:break
        # Broad but small feature pool; branch fitting does not rank against
        # the other branch's outputs.
        def variable_only(p):
            if p[0]=='var':return True
            if p[0]=='const':return False
            if p[0]=='acquired':return all(variable_only(q) for q in p[2])
            return all(variable_only(q) for q in p[1:] if isinstance(q,(tuple,list)))
        branch_pool=sorted([(p,v,c) for v,(c,p) in seen.items() if c<=3 and variable_only(p)],key=lambda e:(e[2],repr(e[0])))[:240]
        # Preserve a variable expression even if vector-equivalent to a
        # constant on a particular demonstration set.
        branch_pool.extend(e for e in atoms if e[0][0]=='var' and e not in branch_pool)
        branch_pool.sort(key=lambda e:(e[2],repr(e[0])))
        def branches(indices):
            nonlocal attempts,stopped
            small=None;out=[]
            for p,v,c in branch_pool:
                if attempts>=total_budget:stopped=True;break
                if small is not None and c>small:break
                attempts+=1
                i=indices[0];j=next((j for j in indices[1:] if v[j]!=v[i]),None)
                if j is None:
                    if all(ys[t]==ys[i] for t in indices):
                        q=('const',ys[i]);cost=1
                    else:continue
                else:
                    dv=v[j]-v[i];dy=ys[j]-ys[i]
                    if dy%dv:continue
                    m=dy//dv;b=ys[i]-m*v[i]
                    if not all(m*v[t]+b==ys[t] for t in indices) or abs(m)>10000 or abs(b)>MAX_VALUE:continue
                    if m==0:q=('const',b);cost=1
                    else:
                        q=p if m==1 else ('mul',('const',m),p);cost=c+(0 if m==1 else 2)
                        if b:q=('add',q,('const',b));cost+=2
                if small is None or cost<small:small=cost;out=[]
                if cost==small:out.append((q,cost))
            return out
        for v,(prior,cost,op,a,b) in sorted(partitions.items(),key=lambda t:(t[1][0],repr(t[1]))):
            if attempts>=total_budget:stopped=True;break
            if best is not None and cost+3>best:continue
            yes=[i for i,t in enumerate(v[:n]) if t];no=[i for i,t in enumerate(v[:n]) if not t]
            aa=branches(yes);bb=branches(no)
            for e,f in product(aa,bb):
                c=cost+e[1]+f[1]+1
                if best is not None and c>best:continue
                q=('if',op,a,b,e[0],f[0]);vv=tuple(evaluate(q,x) for x in xs)
                if not push(q,vv,c):break
            if stopped:break
    # On identical full visible behavior more programs may differ on later data.
    # Mark all semantic-vector deduplication as incomplete for arbitrary future
    # inference: transfer is an explicitly conditional hypothesis, not proof.
    return solutions,dict(attempts=attempts,budget=total_budget,completed_cost=completed,
        minimum_cost=best,frontier_pruned=frontier_pruned,search_truncated=stopped or completed<min(best or 7,7),
        distinct_vectors=len(seen),semantic_deduplication=True)
