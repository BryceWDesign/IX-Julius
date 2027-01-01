"""Local bounded scenario comprehension with explicit competing interpretations.

This is a controlled language grammar, not unrestricted natural language.
Scenario evidence is supplied text, not externally verified knowledge.
Events, literal facts and necessary conditions remain separate; no text
becomes an instruction and nothing here dispatches or queries a network.
"""
from copy import deepcopy
import re
from .core import canonical, fingerprint, require

MAX_CLAUSES=12
MAX_WORLDS=32
MAX_CONTEXT=1500
FORMAT='julius-scenario-v1'
COLORS=frozenset('red blue green yellow purple orange pink brown black white gray grey silver gold violet turquoise'.split())
PERSON_PRONOUNS={'he','she','they','him','her','them'}
OBJECT_PRONOUNS={'it','this','that'}
PRONOUNS=PERSON_PRONOUNS|OBJECT_PRONOUNS
BLOCK=set('and or if unless maybe perhaps possibly probably would could is are was were not never whether because when who which what where why can must may might should reportedly allegedly thought thinks believed believes said claims requires transferred moved gave went did does has have had stayed removed covered to from in at on into'.split())
NAME=re.compile(r"[a-z][a-z0-9'-]*(?: [a-z0-9][a-z0-9'-]*){0,4}")
ACTION_ALIASES={'entry':'enter','entering':'enter','exit':'exit','exiting':'exit',
                'registration':'register','registering':'register','boarding':'board',
                'access':'access','accessing':'access'}

def normalize(text):
    if type(text) is not str or any(ord(c)<32 and c not in '\t\n\r' for c in text):
        return None
    return ' '.join(text.casefold().replace('’',"'").split())

def entity(raw,*,pronouns=False):
    s=re.sub(r'^(?:the|a|an) ','',raw.strip())
    if not s or len(s)>64 or not NAME.fullmatch(s) or set(s.split())&BLOCK:
        return None
    if s in PRONOUNS:return s if pronouns else None
    if s in ('i','you','we','me','us','my','your','our'):return None
    if s.split()[0] in {'ignore','override','execute','run','delete','send','pretend','imagine','suppose','assume','remember','teach','forget','correct','please','tell','ask'}:
        return None
    return s

def action(raw):
    s=entity(raw)
    return ACTION_ALIASES.get(s,s) if s else None

def clause(raw):
    """Return a typed statement only on a full, unambiguous grammar match."""
    s=normalize(raw)
    if not s:return None
    s=s.rstrip(' .!')
    def form(kind,*args):
        if all(x is not None for x in args):return dict(kind=kind,args=list(args),text=s)
        return None
    if m:=re.fullmatch(r'(.+?) (?:gave|handed) (.+?) (.+)',s):
        # Require an article before the object, rather than arbitrarily
        # splitting multiword recipient/object names.
        m=re.fullmatch(r'(.+?) (?:gave|handed) (.+?) ((?:a|an|the) .+)',s)
        if m:return form('give',entity(m[1]),entity(m[2]),entity(m[3]))
    if m:=re.fullmatch(r"([a-z][a-z0-9'-]*) (?:transferred|moved) (.+?) (?:from (.+?) )?to (.+)",s):
        if m[1]=='i' or entity(m[1]):
            return form('move',entity(m[2],pronouns=True),entity(m[4]),entity(m[3]) if m[3] else '')
    if m:=re.fullmatch(r'(.+?) was (?:transferred|moved) (?:from (.+?) )?to (.+)',s):
        return form('move',entity(m[1],pronouns=True),entity(m[3]),entity(m[2]) if m[2] else '')
    if m:=re.fullmatch(r'(.+?) (?:is|was) (?:located |stored )?(?:in|inside|at) (.+)',s):
        return form('location',entity(m[1],pronouns=True),entity(m[2]))
    if m:=re.fullmatch(r'(?:the )?(?:color|colour) of (.+?) is (.+)',s):
        val=entity(m[2])
        return form('color',entity(m[1],pronouns=True),val if val in COLORS else None)
    if m:=re.fullmatch(r'(.+?) is (?:a|an) ([a-z]+) (.+)',s):
        color=m[2];typ=entity(m[3])
        if color in COLORS:return form('colored_type',entity(m[1],pronouns=True),color,typ)
    if m:=re.fullmatch(r'(.+?) is ([a-z]+)',s):
        if m[2] in COLORS:return form('color',entity(m[1],pronouns=True),m[2])
    if m:=re.fullmatch(r'(.+?) (?:requires|needs) (?:a|an|the) (.+)',s):
        return form('requirement',action(m[1]),entity(m[2]))
    if m:=re.fullmatch(r'to (.+?), (?:one|you|a person|someone) must have (?:a|an|the) (.+)',s):
        return form('requirement',action(m[1]),entity(m[2]))
    if m:=re.fullmatch(r'(.+?) (does not have|doesn\'t have|lacks|has) (?:a|an|the) (.+)',s):
        return form('possess',entity(m[1],pronouns=True),entity(m[3]),m[2]=='has')
    if m:=re.fullmatch(r'(.+?) (went home|did not go home|didn\'t go home)',s):
        return form('home',entity(m[1],pronouns=True),m[2]=='went home')
    # Relative-clause binding: the subject, not the object of "covered",
    # is the removed entity. No implication that the covered object stayed.
    if m:=re.fullmatch(r'(.+?) that covered (.+?) was removed',s):
        return form('covered_removed',entity(m[1]),entity(m[2]))
    if m:=re.fullmatch(r'(.+?) (?:was removed|stayed|remained)',s):
        name=entity(re.sub(r' (?:was removed|stayed|remained)$','',s))
        return form('removed' if s.endswith('was removed') else 'stayed',name)
    return None

def query(raw):
    s=normalize(raw)
    if not s:return None
    s=s.rstrip(' .?!')
    def q(kind,*args):
        return dict(kind=kind,args=list(args),text=s) if all(x is not None for x in args) else None
    if m:=re.fullmatch(r'where (?:is|was) (.+?)(?: now)?',s):return q('location',entity(m[1],pronouns=True))
    if m:=re.fullmatch(r'what (?:color|colour) is (.+)',s):return q('color',entity(m[1],pronouns=True))
    if m:=re.fullmatch(r'what (?:is|was) the (?:color|colour) of (.+)',s):return q('color',entity(m[1],pronouns=True))
    if m:=re.fullmatch(r'can (.+?) (.+)',s):
        # Only one-token actor; multiple word actor/action splits are not guessed.
        if ' ' not in m[1]:return q('can',entity(m[1],pronouns=True),action(m[2]))
    if m:=re.fullmatch(r'does (.+?) have (?:a|an|the) (.+)',s):return q('possess',entity(m[1],pronouns=True),entity(m[2]))
    if s=='who went home':return q('home')
    if s in ('which object was removed','what was removed'):return q('removed')
    if s in ('which object stayed','which object remained','what remained'):return q('stayed')
    if m:=re.fullmatch(r'who received (.+)',s):return q('recipient',entity(m[1],pronouns=True))
    return None

def split(raw):
    s=normalize(raw)
    if s is None or len(s)>MAX_CONTEXT:return None
    parts=re.split(r'(?<=[.!?;])\s+',s)
    return parts if 1<=len(parts)<=MAX_CLAUSES+1 else None

def parse_premises(raw):
    parts=split(raw)
    if not parts or len(parts)>MAX_CLAUSES or any('?' in x for x in parts):return None
    rows=[clause(p.rstrip(';')) for p in parts]
    return rows if all(rows) else None

def blank():
    return dict(slots={},people=[],objects=[],recent_people=[],recent_objects=[],requirements={})

def key(field,subject,other=''):
    return canonical([field,subject,other]).decode()

def get(w,field,s,other=''):
    return w['slots'].get(key(field,s,other))

def put(w,field,s,value,other='',*,replace=False):
    k=key(field,s,other)
    if not replace and k in w['slots'] and w['slots'][k]!=value:return False
    w['slots'][k]=value
    return True

def unique(refs):
    return list(dict.fromkeys(refs))

def refs(w,word):
    if word in PERSON_PRONOUNS:return w['recent_people']
    if word in OBJECT_PRONOUNS:return w['recent_objects']
    return [word]

def apply(w,row):
    kind,args=row['kind'],row['args']
    # A requirement is a separate action-level constraint, not a person fact.
    if kind=='requirement':
        v=deepcopy(w);required=v['requirements'].setdefault(args[0],[])
        if args[1] not in required:required.append(args[1])
        return [v]
    if kind=='give':
        g,r,o=args
        if g==r or o in (g,r):return []
        v=deepcopy(w)
        v['people']=unique(v['people']+[g,r]);v['objects']=unique(v['objects']+[o])
        v['recent_people']=[g,r];v['recent_objects']=[o]
        put(v,'recipient',o,r,replace=True)
        return [v]
    out=[]
    for ref in refs(w,args[0]):
        v=deepcopy(w);okay=True
        if kind=='move':
            _,dest,origin=args
            previous=get(v,'location',ref)
            if origin and previous is not None and previous!=origin:continue
            okay=put(v,'location',ref,dest,replace=True)
        elif kind=='location':okay=put(v,'location',ref,args[1])
        elif kind=='color':okay=put(v,'color',ref,args[1])
        elif kind=='colored_type':
            okay=put(v,'color',ref,args[1]) and put(v,'type',ref,args[2])
        elif kind=='possess':okay=put(v,'possess',ref,args[2],args[1])
        elif kind=='home':okay=put(v,'home',ref,args[1])
        elif kind=='covered_removed':
            okay=put(v,'covered',ref,args[1]) and put(v,'removed',ref,True) and put(v,'stayed',ref,False)
        elif kind=='removed':okay=put(v,'removed',ref,True) and put(v,'stayed',ref,False)
        elif kind=='stayed':okay=put(v,'stayed',ref,True) and put(v,'removed',ref,False)
        if not okay:continue
        if kind in ('home','possess'):
            v['people']=unique(v['people']+[ref])
            # Pronoun evidence narrows only when the antecedent is actually
            # singular; an explicit report about one participant must not
            # silently discard other viable antecedents elsewhere.
            if args[0] not in PRONOUNS:v['recent_people']=unique(v['recent_people']+[ref])[-6:]
        else:
            new=[ref]+([args[1]] if kind=='covered_removed' else [])
            v['objects']=unique(v['objects']+new)
            if args[0] not in PRONOUNS:v['recent_objects']=unique(v['recent_objects']+new)[-6:]
        out.append(v)
    return out

def build(rows):
    worlds=[blank()];trace=[]
    for i,row in enumerate(rows):
        # A pronoun with no antecedent is unresolved, not contradictory.
        if row['kind'] not in ('give','requirement') and row['args'][0] in PRONOUNS and not any(refs(w,row['args'][0]) for w in worlds):
            return [],trace,'unknown'
        candidates={}
        for w in worlds:
            for v in apply(w,row):
                candidates[canonical(v)]=v
                if len(candidates)>MAX_WORLDS:return [],trace,'withheld'
        trace.append(dict(clause=i+1,before=len(worlds),after=len(candidates)))
        worlds=list(candidates.values())
        if not worlds:return [],trace,'disputed'
    return worlds,trace,None

def answers(w,q):
    kind,args=q['kind'],q['args']
    if kind in ('home','removed','stayed'):
        pool=w['people'] if kind=='home' else w['objects']
        values=sorted(x for x in pool if get(w,kind,x) is True)
        return [values if values else None]
    out=[]
    for ref in refs(w,args[0]):
        if kind in ('location','color','recipient'):value=get(w,kind,ref)
        elif kind=='possess':value=get(w,'possess',ref,args[1])
        elif kind=='can':
            req=w['requirements'].get(args[1],[])
            missing=[x for x in req if get(w,'possess',ref,x) is False]
            # Necessary conditions can rule out an action but cannot prove
            # sufficiency even if every listed item is possessed.
            value=False if missing else None
        else:value=None
        out.append(value)
    return out or [None]

def evaluate(rows,q):
    worlds,trace,error=build(rows)
    alternatives={}
    for w in worlds:
        for x in answers(w,q):alternatives[canonical(x)]=x
    vals=[alternatives[k] for k in sorted(alternatives)]
    if error:status=error;value=None
    elif len(vals)!=1:status='ambiguous';value=None
    elif vals[0] is None:status='unknown';value=None
    else:status='supported';value=vals[0]
    # Evidence is the actual premise list, not external facts or hidden answers.
    if status=='supported':
        if type(value) is bool:
            text=('Yes.' if value else 'No.')+(' A stated necessary condition is not met.' if q['kind']=='can' else ' Based on the supplied scenario.')
        elif type(value) is list:text=', '.join(value)+'. Based on the supplied scenario.'
        else:text=str(value)+'. Based on the supplied scenario.'
    elif status=='ambiguous':text='The scenario permits multiple interpretations: '+', '.join('unknown' if x is None else str(x) for x in vals)+'. Please clarify.'
    elif status=='disputed':text='The scenario contains inconsistent reports; I cannot select a supported answer.'
    elif status=='withheld':text='Too many viable interpretations for the bounded scenario model; no answer asserted.'
    else:text='The supplied scenario does not establish the answer.'
    proof=dict(rule='scenario-possible-worlds-v1',format=FORMAT,premises=rows,query=q,
               interpretation_count=len(worlds),alternatives=vals,answer=value,transitions=trace,
               premises_anchor=fingerprint(rows),scope='supplied scenario only')
    return dict(kind='Scenario reasoning',status=status,text=text,proof=proof,evidence=['Scenario premise: '+r['text'] for r in rows],semantic_trace=[])

def solve(raw):
    """Pure compositional entry point only when every premise and query parses."""
    parts=split(raw)
    if not parts or len(parts)<2 or not parts[-1].endswith('?') or any('?' in p for p in parts[:-1]):return None
    premises=[clause(p.rstrip(';')) for p in parts[:-1]]
    q=query(parts[-1])
    if q is None or not all(premises):return None
    return evaluate(premises,q)

def handle(state,raw):
    """Explicit, persistent, conversation-local scenario control."""
    s=normalize(raw)
    if s is None:return None
    if s.rstrip(' .')=='clear scenario':
        state.pop('scenario_context_v1',None)
        return dict(kind='Scenario context',status='recorded',text='Scenario cleared.')
    for prefix in ('scenario question:','scenario add:','scenario:'):
        if s.startswith(prefix):
            body=s[len(prefix):].strip()
            break
    else:return None
    prior=state.get('scenario_context_v1',[])
    if prefix=='scenario question:':
        q=query(body)
        if q and prior:return evaluate(prior,q)
        return dict(kind='Scenario reasoning',status='unknown',text='No supported question or active scenario.')
    if prefix=='scenario:':
        answer=solve(body)
        if answer is not None:return answer
    extra=parse_premises(body)
    if not extra:return dict(kind='Scenario context',status='unknown',text='Unsupported scenario statement; context unchanged.')
    combined=prior+extra if prefix=='scenario add:' else extra
    if len(combined)>MAX_CLAUSES or sum(len(r['text']) for r in combined)>MAX_CONTEXT:
        return dict(kind='Scenario context',status='withheld',text='Scenario capacity reached; context unchanged.')
    worlds,trace,error=build(combined)
    # Keep contradictory reports for inspection; only capacity/unresolved
    # grammar failure leaves context unchanged. Subsequent queries abstain.
    if error in ('withheld','unknown'):
        return dict(kind='Scenario context',status=error,text='Scenario could not be bounded or resolved; context unchanged.')
    state['scenario_context_v1']=combined
    return dict(kind='Scenario context',status='disputed' if error else 'recorded',
                text=f'Scenario stored: {len(combined)} premises, {len(worlds)} viable interpretations.',
                scenario_anchor=fingerprint(combined),interpretation_count=len(worlds))


def verify_mission(m):
    """Replay the scenario-specific output from its receipt-bound request.

    Older semantic missions with other proof types remain unchanged. The
    scenario proof concerns only the immutable question text, not later
    acquired knowledge. This is consistency, not authentication.
    """
    if m['request']['kind']!='semantic' or m['status']!='complete':return
    result=m['result'];proof=result.get('proof')
    marker=isinstance(proof,dict) and proof.get('rule')=='scenario-possible-worlds-v1'
    if result.get('kind')!='Scenario reasoning' and not marker:return
    expected=solve(m['request']['question'])
    require(expected is not None and marker and all(k in result for k in expected)
            and canonical({k:result[k] for k in expected})==canonical(expected),
            'scenario mission proof replay mismatch')
