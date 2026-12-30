"""Object-centric, bounded spatial concept composition; no benchmark task IDs."""
from collections import Counter,deque
from functools import lru_cache
from itertools import product

def grid(g):return tuple(tuple(r) for r in g)
def valid(g):
    return g is not None and 1<=len(g)<=30 and 1<=len(g[0])<=30 and all(len(r)==len(g[0]) for r in g)
def trans(g):return tuple(zip(*g))
def rot(g):return trans(g[::-1])
def bg(g,mode):
    if mode=='zero':return 0
    if mode=='corner':return g[0][0]
    c=Counter(v for r in g for v in r);return min(c,key=lambda x:(-c[x],x))

@lru_cache(maxsize=512)
def components(g,background,separate):
    h,w=len(g),len(g[0]);seen=set();out=[]
    for i,j in product(range(h),range(w)):
        if (i,j) in seen or g[i][j]==background:continue
        color=g[i][j];todo=[(i,j)];seen.add((i,j));points=[]
        while todo:
            a,b=todo.pop();points.append((a,b))
            for u,v in ((a-1,b),(a+1,b),(a,b-1),(a,b+1)):
                if 0<=u<h and 0<=v<w and (u,v) not in seen and g[u][v]!=background and (not separate or g[u][v]==color):
                    seen.add((u,v));todo.append((u,v))
        out.append(tuple(sorted(points)))
    return tuple(out)

def bounds(points):
    if not points:return None
    return min(p[0] for p in points),min(p[1] for p in points),max(p[0] for p in points)+1,max(p[1] for p in points)+1
def cut(g,b):return tuple(r[b[1]:b[3]] for r in g[b[0]:b[2]]) if b else None
def canvas(g,background,points):
    pts=set(points);return tuple(tuple(v if (i,j) in pts else background for j,v in enumerate(r)) for i,r in enumerate(g))
def choose(cs,selector):
    if not cs:return None
    if selector=='first':return min(cs)
    if selector=='last':return max(cs)
    sizes=[len(c) for c in cs];size=max(sizes) if selector=='largest' else min(sizes)
    winners=[c for c in cs if len(c)==size]
    return winners[0] if len(winners)==1 else None

def operation(g,p):
    k=p[0];h,w=len(g),len(g[0])
    if k=='id':return g
    if k=='geometry':
        q=p[1]
        if q=='flip-h':return tuple(r[::-1] for r in g)
        if q=='flip-v':return g[::-1]
        if q=='transpose':return trans(g)
        if q=='anti':return trans(tuple(r[::-1] for r in g[::-1]))
        if q=='rot90':return rot(g)
        if q=='rot180':return tuple(r[::-1] for r in g[::-1])
        if q=='rot270':return rot(rot(rot(g)))
    if k=='border':
        t=p[1];return tuple(r[t:w-t] for r in g[t:h-t]) if h>2*t and w>2*t else None
    if k=='crop':
        background=bg(g,p[1]);return cut(g,bounds([(i,j) for i,r in enumerate(g) for j,v in enumerate(r) if v!=background]))
    if k=='crop-color':
        return cut(g,bounds([(i,j) for i,r in enumerate(g) for j,v in enumerate(r) if v==p[1]]))
    if k=='object':
        mode,separate,selector,action=p[1:5];background=bg(g,mode)
        points=choose(components(g,background,separate),selector)
        if points is None:return None
        masked=canvas(g,background,points)
        if action=='extract':return cut(masked,bounds(points))
        if action=='box':return cut(g,bounds(points))
        if action=='isolate':return masked
        if action=='erase':
            pts=set(points);return canvas(g,background,[(i,j) for i in range(h) for j in range(w) if (i,j) not in pts])
        if action=='paint':
            color=p[5];pts=set(points)
            return tuple(tuple(color if (i,j) in pts else v for j,v in enumerate(r)) for i,r in enumerate(g))
    if k=='components':
        mode,separate,action=p[1:4];background=bg(g,mode);cs=components(g,background,separate)
        if not cs:return None
        if action in ('colors-h','colors-v'):
            out=tuple(g[c[0][0]][c[0][1]] for c in cs)
            return (out,) if action=='colors-h' else tuple((a,) for a in out)
        if action=='count':
            color=p[4];return ((color,)*len(cs),) if len(cs)<=30 else None
        out=[list(r) for r in g]
        for c in cs:
            a,b,u,v=bounds(c);color=g[c[0][0]][c[0][1]] if len(p)==4 else p[4]
            for i in range(a,u):
                for j in range(b,v):
                    if action=='fill-box' or (i in (a,u-1) or j in (b,v-1)):
                        if out[i][j]==background:out[i][j]=color
        return grid(out)
    if k=='holes':
        background=bg(g,p[1]);color=p[2];todo=[];outer=set()
        for i,j in product(range(h),range(w)):
            if (i in (0,h-1) or j in (0,w-1)) and g[i][j]==background:todo.append((i,j));outer.add((i,j))
        while todo:
            a,b=todo.pop()
            for i,j in ((a-1,b),(a+1,b),(a,b-1),(a,b+1)):
                if 0<=i<h and 0<=j<w and (i,j) not in outer and g[i][j]==background:outer.add((i,j));todo.append((i,j))
        return tuple(tuple(color if v==background and (i,j) not in outer else v for j,v in enumerate(r)) for i,r in enumerate(g))
    if k=='expand':
        mode,f=p[1:]
        if mode in ('tile-h','mirror-h') and w*f<=30:return tuple(r*f if mode=='tile-h' else r+r[::-1] for r in g)
        if mode in ('tile-v','mirror-v') and h*f<=30:return g*f if mode=='tile-v' else g+g[::-1]
        if mode=='scale' and max(h,w)*f<=30:return tuple(tuple(v for v in r for _ in range(f)) for r in g for _ in range(f))
        if mode=='scale-down' and h%f==w%f==0:
            if all(g[i+a][j+b]==g[i][j] for i in range(0,h,f) for j in range(0,w,f) for a,b in product(range(f),repeat=2)):
                return tuple(tuple(g[i][j] for j in range(0,w,f)) for i in range(0,h,f))
        return None
    if k=='compress':
        rows=tuple(r for i,r in enumerate(g) if i==0 or r!=g[i-1])
        if p[1]=='rows':return rows
        cols=trans(g if p[1]=='cols' else rows)
        return trans(tuple(r for i,r in enumerate(cols) if i==0 or r!=cols[i-1]))
    if k=='color-map':
        m=dict(p[1]);return tuple(tuple(m.get(v,v) for v in r) for r in g) if all(v in m for r in g for v in r) else None
    if k=='replace':
        a,b=p[1:];return tuple(tuple(b if v==a else v for v in r) for r in g)
    if k=='acquired':
        from .expansion_programs import validate
        from .asc_models import evaluate
        return evaluate('grid',validate('grid',p[1]),g)
    if k=='solid':
        a=p[1];return tuple((a,)*w for _ in range(h))
    raise ValueError('spatial operator')

def evaluate(program,g):
    g=grid(g)
    if not isinstance(program,(tuple,list)) or not 1<=len(program)<=4:raise ValueError('spatial program size')
    for p in program:
        g=operation(g,p)
        if not valid(g):return None
        g=grid(g)
    return g

def palette(gs):return sorted({v for g in gs for r in g for v in r})
def learn_map(gs,ys):
    m={}
    for g,y in zip(gs,ys):
        if len(g)!=len(y) or len(g[0])!=len(y[0]):return None
        for a,b in zip((v for r in g for v in r),(v for r in y for v in r)):
            if a in m and m[a]!=b:return None
            m[a]=b
    return ('color-map',tuple(sorted(m.items()))) if any(a!=b for a,b in m.items()) else None

def operations(xs,ys,library):
    colors=palette(xs+ys);out_colors=palette(ys)
    yield ('id',)
    for k in ('flip-h','flip-v','transpose','anti','rot90','rot180','rot270'):yield ('geometry',k)
    for k in (1,2):yield ('border',k)
    for mode in ('zero','majority','corner'):yield ('crop',mode)
    for c in colors:yield ('crop-color',c)
    for mode in ('tile-h','tile-v','scale','scale-down','mirror-h','mirror-v'):
        for f in ((2,) if mode.startswith('mirror') else (2,3)):yield ('expand',mode,f)
    for mode in ('rows','cols','both'):yield ('compress',mode)
    for mode,separate in product(('zero','majority'),(True,False)):
        for sel,act in product(('largest','smallest','first','last'),('extract','box','isolate','erase')):
            yield ('object',mode,separate,sel,act)
        for act in ('fill-box','outline','colors-h','colors-v'):yield ('components',mode,separate,act)
        for c in out_colors:
            for sel in ('largest','smallest'):
                yield ('object',mode,separate,sel,'paint',c)
            yield ('components',mode,separate,'count',c)
            yield ('components',mode,separate,'fill-box',c)
    for mode,c in product(('zero','majority'),out_colors):yield ('holes',mode,c)
    for a,b in product(colors,out_colors):
        if a!=b:yield ('replace',a,b)
    for c in out_colors:yield ('solid',c)
    for e in library:
        if e['kind']=='grid':yield ('acquired',e['program'])

def score(gs,ys):
    # Shape plus normalized mismatch; for unequal shapes, use palette/area cues.
    d=0
    for g,y in zip(gs,ys):
        if g is None:d+=4;continue
        h,w=len(g),len(g[0]);a,b=len(y),len(y[0])
        d+=abs(h-a)/max(h,a)+abs(w-b)/max(w,b)
        if (h,w)==(a,b):d+=sum(i!=j for r,t in zip(g,y) for i,j in zip(r,t))/(h*w)
        else:d+=1+len(set(palette([g]))^set(palette([y])))/10
    return d

def search(rows,targets,library,budget):
    xs=[grid(x) for x,_ in rows];ys=[grid(y) for _,y in rows];tx=[grid(x) for x in targets];allx=xs+tx;n=len(xs)
    ops=list(operations(xs,ys,library));tries=0;work=0;seen={};fits=[];truncated=False
    # Count candidate attempts and visible-cell work. No target outputs consulted.
    work_limit=8_000_000
    def propose(p,v):
        nonlocal tries,work,truncated
        if tries>=budget or work>=work_limit:truncated=True;return None
        tries+=1;work+=sum(len(g)*len(g[0]) for g in v if g is not None)
        new=[]
        for g in v:
            if g is None:new.append(None);continue
            q=operation(g,p[-1]);new.append(grid(q) if valid(q) else None)
        if any(g is None for g in new[:n]):return None
        return tuple(new)
    def add(p,v,front):
        if v is None:return
        if list(v[:n])==ys:fits.append(p)
        if v in seen and seen[v]<=len(p):return
        seen[v]=len(p)
        front.append((score(v[:n],ys),repr(p),p,v))
    # Fast path: all primitives and color maps learned from aligned examples.
    front=[];mapped=[]
    for op in ops:
        v=propose((op,),allx);add((op,),v,front)
        if v is not None:
            m=learn_map(v[:n],ys)
            if m:
                q=(m,) if op[0]=='id' else (op,m)
                vv=propose(q,v);add(q,vv,mapped)
        if truncated:break
    # Consider only least structural length among fits. Map fitting counts as
    # a separate operation; search beam is explicitly incomplete.
    if fits:
        size=min(map(len,fits))
        if size==1 or truncated:return [p for p in fits if len(p)==size],dict(attempts=tries,budget=budget,cell_work=work,depth=1,search_truncated=truncated,beam_pruned=False)
    # Compose functional concepts around promising intermediate states. Do not
    # rank target outputs; they are unavailable.
    front=sorted(front,key=lambda e:e[:2]);beam_width=14
    beam_pruned=len(front)>beam_width;depth=1
    # If already a two-operation match, examine two-operation alternatives.
    for dep in (2,3):
        if fits and min(map(len,fits))<dep:break
        next_front=[]
        for _,_,old,v in front[:beam_width]:
            for op in ops:
                if op[0]=='id':continue
                p=old+(op,);vv=propose(p,v);add(p,vv,next_front)
                if vv is not None and dep<3 and not fits:
                    m=learn_map(vv[:n],ys)
                    if m:
                        q=p+(m,);add(q,propose(q,vv),next_front)
                if truncated:break
            if truncated:break
        depth=dep
        if truncated or fits:break
        front=sorted(next_front,key=lambda e:e[:2]);beam_pruned|=len(front)>beam_width
        if not front:break
    size=min(map(len,fits)) if fits else 0
    return [p for p in fits if len(p)==size],dict(attempts=tries,budget=budget,cell_work=work,depth=depth,search_truncated=truncated,beam_pruned=beam_pruned,distinct_vectors=len(seen))
