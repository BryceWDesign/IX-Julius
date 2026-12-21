import random, itertools, collections
A=('vop','zef','nix')
def run(seed):
 r=random.Random(seed); n=7
 # A cycle ensures reachability; remaining transitions random. Aliased sensor labels.
 perm=list(range(n));r.shuffle(perm); nxt={s:{A[0]:perm[(perm.index(s)+1)%n],A[1]:r.randrange(n),A[2]:r.randrange(n)} for s in range(n)}
 obs={s:('m' if s%3==0 else 'q' if s%3==1 else 'p') for s in range(n)}
 def trace(w):
  s=0; out=[obs[s]]
  for a in w:s=nxt[s][a];out.append(obs[s])
  return tuple(out)
 cache={}
 def query(w):
  if w not in cache:cache[w]=trace(w)
  return cache[w][-1]
 S=[()];E=[()]; rounds=0
 dev=random.Random(10000+seed)
 def row(w):return tuple(query(w+e) for e in E)
 def predict(w,model):
  state, labels, trans=model;out=[labels[state]]
  for a in w:state=trans[state,a];out.append(labels[state])
  return tuple(out)
 while rounds<30:
  # standard observation-table closure and consistency
  while True:
   reps={row(s):s for s in S}
   missing=next((s+(a,) for s in S for a in A if row(s+(a,)) not in reps),None)
   if missing is not None:S.append(missing);continue
   extra=None
   for s,t in itertools.combinations(S,2):
    if row(s)!=row(t):continue
    for a in A:
     x,y=row(s+(a,)),row(t+(a,))
     if x!=y:extra=(a,)+next(e for e,u,v in zip(E,x,y) if u!=v);break
    if extra is not None:break
   if extra is not None:E.append(extra);continue
   break
  reps={row(s):s for s in S}; model=(row(()),{k:k[0] for k in reps},{(k,a):row(s+(a,)) for k,s in reps.items() for a in A})
  rounds+=1
  # bounded random counterexample search, not equivalence oracle
  bad=None
  for _ in range(160):
   w=tuple(dev.choice(A) for _ in range(dev.randint(1,18)));query(w)
   if predict(w,model)!=cache[w]:bad=w;break
  if bad is None:break
  for i in range(1,len(bad)+1):
   p=bad[:i]
   if p not in S:S.append(p)
 # baseline using exact same measurement traces; one-step current observation + action only
 counts=collections.defaultdict(collections.Counter)
 for w,ys in cache.items():
  for a,y,z in zip(w,ys,ys[1:]):counts[y,a][z]+=1
 def baseline(w):
  y=cache[()][0];out=[y]
  for a in w:
   c=counts[y,a];y=c.most_common(1)[0][0] if c else None;out.append(y)
  return tuple(out)
 test=random.Random(20000+seed); correct=control=0; N=200
 held=set()
 while len(held)<N:
  w=tuple(test.choice(A) for _ in range(test.randint(20,35)))
  if w in cache or w in held:continue
  held.add(w);truth=trace(w);correct+=predict(w,model)==truth;control+=baseline(w)==truth
 return len(reps),len(cache),sum(len(w) for w in cache),correct,control,rounds
rows=[run(s) for s in range(8)]
print('seed discovered_states queries actions correct baseline rounds')
for i,row in enumerate(rows):print(i,*row)
print('total exact trajectories',sum(r[3] for r in rows),sum(r[4] for r in rows),'of',len(rows)*200)
