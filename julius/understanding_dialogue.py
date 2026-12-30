"""Bounded semantic discourse: named categories, exclusions, order and directions.

Open-world answers use explicit proofs; no absence-as-false. Parse only complete
clauses, never silently ignore an unread portion. All assertions retain wording.
"""
from collections import defaultdict,deque
from copy import deepcopy
import re
from .core import require
TERM=r'[a-z][a-z0-9_-]{0,31}'
ART=r'(?:a |an |the )?'
MAX_FACTS=160
DIRECTIONS={'north':(1,0),'south':(-1,0),'east':(0,1),'west':(0,-1),
            'northeast':(1,1),'northwest':(1,-1),'southeast':(-1,1),'southwest':(-1,-1)}

def empty():return {'statements':[]}
def concept(s):
    # Preserve invented singular labels; plurals normalize only in explicit
    # all/no plural clauses, not by guessing arbitrary term endings.
    return s.strip()
def parse_clause(text):
    s=text.strip().casefold()
    m=re.fullmatch(rf'(?:every|all) {ART}({TERM}) (?:is|are) {ART}({TERM})',s)
    if m:
        a,b=m.groups()
        if s.startswith('all ') and ' are ' in s:
            a=a[:-1] if a.endswith('s') and len(a)>1 else a
            b=b[:-1] if b.endswith('s') and len(b)>1 else b
        return ('subclass',a,b)
    m=re.fullmatch(rf'no {ART}({TERM}) (?:is|are) {ART}({TERM})',s)
    if m:
        a,b=m.groups()
        if ' are ' in s:
            a=a[:-1] if a.endswith('s') and len(a)>1 else a
            b=b[:-1] if b.endswith('s') and len(b)>1 else b
        return ('exclude',a,b)
    m=re.fullmatch(rf'({TERM}) (?:is|lies|sits) (north|south|east|west|northeast|northwest|southeast|southwest) of ({TERM})',s)
    if m:return ('direction',m[1],m[2],m[3])
    m=re.fullmatch(rf'({TERM}) (?:happens |occurs |takes place |is )?(before|after) ({TERM})',s)
    if m:return ('before',m[1],m[3]) if m[2]=='before' else ('before',m[3],m[1])
    m=re.fullmatch(rf'({TERM}) is (not )?{ART}({TERM})',s)
    if m:return ('notmember' if m[2] else 'member',m[1],m[3])
    # Generic named binary relationship: explicit finite graph facts, not
    # assumed transitive or symmetric.
    m=re.fullmatch(rf'({TERM}) relates-by ({TERM}) to ({TERM})',s)
    if m:return ('relation',m[2],m[1],m[3])
    return None

def parse_query(s):
    s=s.strip().casefold().rstrip('?')
    m=re.fullmatch(rf'(?:can|could) {ART}({TERM}) be {ART}({TERM})',s)
    if m:return ('possible',m[1],m[2])
    m=re.fullmatch(rf'is ({TERM}) {ART}({TERM})',s)
    if m:return ('member',m[1],m[2])
    m=re.fullmatch(rf'(?:does|did) ({TERM}) (?:happen |occur |take place |come )?(before|after) ({TERM})',s)
    if m:return ('before',m[1],m[3]) if m[2]=='before' else ('before',m[3],m[1])
    m=re.fullmatch(rf'(?:which direction is|where is) ({TERM}) (?:from|relative to) ({TERM})',s)
    if m:return ('direction',m[1],m[2])
    m=re.fullmatch(rf'does ({TERM}) relate-by ({TERM}) to ({TERM})',s)
    if m:return ('relation',m[2],m[1],m[3])
    return None

def reach(edges,a):
    seen={a:[]};q=deque([a])
    while q:
        x=q.popleft()
        for y,w in edges[x]:
            if y not in seen:seen[y]=seen[x]+[w];q.append(y)
    return seen

def infer(scene,q):
    subs=defaultdict(list);orders=defaultdict(list);dirs=defaultdict(list);excl=[];members=defaultdict(list);neg=defaultdict(list);relations={}
    for r in scene['statements']:
        t=r['clause'];w=r['wording'];k=t[0]
        if k=='subclass':subs[t[1]].append((t[2],w))
        elif k=='exclude':excl.append((t[1],t[2],w))
        elif k=='member':members[t[1]].append((t[2],w))
        elif k=='notmember':neg[t[1]].append((t[2],w))
        elif k=='before':orders[t[1]].append((t[2],w))
        elif k=='direction':
            dy,dx=DIRECTIONS[t[2]];dirs[t[3]].append((t[1],dy,dx,w));dirs[t[1]].append((t[3],-dy,-dx,w))
        elif k=='relation':relations[tuple(t[1:])]=w
    def result(status,text,proof=(),answer=None):
        return dict(kind='Semantic understanding',status=status,text=text,evidence=list(dict.fromkeys(proof)),answer=answer)
    def membership(positive,negative):
        known={}
        for a,w in positive:
            for b,path in reach(subs,a).items():known.setdefault(b,[w]+path)
        forbidden={a:[w] for a,w in negative}
        for a,b,w in excl:
            if a in known:forbidden.setdefault(b,known[a]+[w])
            if b in known:forbidden.setdefault(a,known[b]+[w])
        # Not a superclass entails not a subclass, via sound contrapositive.
        for a in set(subs)|set(known)|set(forbidden):
            anc=reach(subs,a)
            for b in list(forbidden):
                if b in anc:forbidden.setdefault(a,anc[b]+forbidden[b])
        return known,forbidden
    if q[0] in ('member','possible'):
        _,a,b=q
        if q[0]=='possible':
            aa,nn=membership([(a,'Assume an entity is '+a+'.')],[])
            # Check whether the second class is incompatible with the assumption.
            bb,bn=membership([(b,'Assume the same entity is '+b+'.')],[])
            clashes=(set(aa)&set(bn))|(set(bb)&set(nn))
            # A class that entails its own exclusion has no consistent member.
            clashes |= (set(aa)&set(nn))|(set(bb)&set(bn))
            if clashes:
                c=sorted(clashes)[0];proof=aa.get(c,[])+bb.get(c,[])+nn.get(c,[])+bn.get(c,[])
                return result('recorded',f'No. Under those supplied category rules, the memberships conflict.',proof,False)
            return result('unknown','I cannot establish whether that combination is possible from the supplied rules.')
        known,forbidden=membership(members[a],neg[a])
        if b in known and b in forbidden:return result('disputed',f'Conflicting evidence for {a} being {b}.',known[b]+forbidden[b])
        if b in known:return result('recorded',f'Yes. {a} is {b}.',known[b],True)
        if b in forbidden:return result('recorded',f'No. {a} is not {b}.',forbidden[b],False)
        return result('unknown',f'I cannot establish whether {a} is {b}.')
    if q[0]=='before':
        _,a,b=q
        if a==b:return result('recorded','No. Strict precedence is irreflexive.',(),False)
        ab=reach(orders,a);ba=reach(orders,b)
        if b in ab and a in ba:return result('disputed','The given order contains a cycle.',ab[b]+ba[a])
        if b in ab:return result('recorded',f'Yes. {a} precedes {b}.',ab[b],True)
        if a in ba:return result('recorded',f'No. {b} precedes {a}.',ba[a],False)
        return result('unknown','No ordering proof connects those events.')
    if q[0]=='direction':
        _,a,b=q
        if a==b:return result('recorded','Same location relative to itself.',(),'same')
        # Directions are qualitative, not unit-length distances. Mixed signs
        # on any axis yield unknown rather than assuming cancellation.
        answers={};todo=[(b,(b,),[],[],[])];steps=0
        while todo and steps<1024:
            node,visited,dy,dx,proof=todo.pop();steps+=1
            if node==a:
                def sign(v):
                    u=set(v)-{0};return next(iter(u)) if len(u)==1 else 0 if not u else None
                y,x=sign(dy),sign(dx)
                if y is not None and x is not None:answers.setdefault((y,x),proof)
                continue
            if len(visited)>=9:continue
            for z,y,x,w in dirs[node]:
                if z not in visited:todo.append((z,visited+(z,),dy+[y],dx+[x],proof+[w]))
        if len(answers)>1:return result('disputed','The supplied directional paths conflict.',sum(answers.values(),[]))
        if todo:return result('unknown','The directional path search exceeded its bound.')
        if answers:
            y,x=next(iter(answers));word=next((k for k,v in DIRECTIONS.items() if v==(y,x)),None)
            if word:return result('recorded',f'{a} is {word} of {b}.',answers[y,x],word)
        return result('unknown','The directional relations are insufficient to determine a unique direction.')
    if tuple(q[1:]) in relations:return result('recorded','Yes, that relationship was supplied.',[relations[tuple(q[1:])]],True)
    return result('unknown','That relationship is not established.')

def respond(state,msg):
    raw=msg.strip();explicit=raw.casefold().startswith('understand:')
    if explicit:raw=raw[len('understand:'):].strip()
    else:
        # Auto-route only a fully recognized multi-clause problem or directional
        # question. Existing one-clause legacy dialogue remains compatible.
        if not ('?' in raw and ('.' in raw[:-1] or ';' in raw or raw.casefold().startswith('if '))):return None
    if raw.casefold()=='reset' and explicit:
        state['understanding']=empty()
        return dict(kind='Semantic understanding',status='recorded',text='Semantic scene cleared.',evidence=[])
    # Compound hypotheticals are temporary, unlike separately supplied facts.
    temporary=raw.casefold().startswith('if ')
    if temporary:
        raw=raw[3:]
        raw=re.sub(r',\s*(then\s+)?(?=(?:can|could|is|does|did|where|which)\b)', '; ',raw,flags=re.I)
        raw=re.sub(r'\s+and\s+(?=(?:every|all|no)\b)','; ',raw,flags=re.I)
    raw=re.sub(r'\s*,?\s+and\s+(?=[A-Za-z][A-Za-z0-9_-]*\s+(?:is |takes place |occurs |happens |before |after ))','; ',raw)
    clauses=[x.strip() for x in re.split(r'[.;]+',raw) if x.strip()]
    if not clauses:return None
    q=parse_query(clauses[-1]) if clauses[-1].endswith('?') else None
    facts=clauses[:-1] if q else clauses
    parsed=[parse_clause(c) for c in facts]
    if any(p is None for p in parsed) or (clauses[-1].endswith('?') and q is None):
        if not explicit:return None
        return dict(kind='Semantic understanding',status='unknown',text='I could not parse every clause. No semantic facts were changed. Try explicit category, order or direction statements.',evidence=[])
    if not explicit and not q:return None
    scene=deepcopy(state.get('understanding',empty()))
    if len(scene['statements'])+len(parsed)>MAX_FACTS:
        return dict(kind='Semantic understanding',status='unknown',text='Semantic scene capacity reached. Reset the scene before adding more.',evidence=[])
    for clause,wording in zip(parsed,facts):
        row=dict(clause=list(clause),wording=wording)
        if row not in scene['statements']:scene['statements'].append(row)
    if not temporary:state['understanding']=scene
    r=infer(scene,q) if q else dict(kind='Semantic understanding',status='recorded',text=f'Recorded {len(parsed)} semantic statement(s).',evidence=facts)
    state['why']='; '.join(r['evidence'])[:6000] or r['text']
    return r
