"""Evidence-governed local knowledge acquisition; typed facts, not unrestricted agents."""
from collections import defaultdict, Counter, deque
import json
import random
import re

from .core import require, fingerprint
from .knowledge_sources import MAX_PASSAGE, normalize, terms

RELATIONS = {'definition','is_a','part_of','located_in','property','uses','supports','requires','includes','contains'}
ATTRIBUTE = re.compile(r'attribute:[\w -]{1,48}')
BLOCK = re.compile(r"\b(?:if|unless|maybe|perhaps|possibly|probably|might|could|reportedly|allegedly|suppose|imagine|should|would|may|either|neither|or|and|but|because|although|however|according to)\b",re.I)
PATTERNS = [
    (r'(.+?) (?:means|is defined as) (.+)', 'definition', True),
    (r'the (.+?) of (.+?) is (.+)', 'attribute', True),
    (r'(.+?) is not (?:a|an) (.+)', 'is_a', False),
    (r'(?:every )?(.+?) is (?:a|an) (.+)', 'is_a', True),
    (r'(.+?) is not part of (.+)', 'part_of', False),
    (r'(.+?) is part of (.+)', 'part_of', True),
    (r'(.+?) is not located in (.+)', 'located_in', False),
    (r'(.+?) is located in (.+)', 'located_in', True),
    (r'(.+?) (?:lacks|does not have) (.+)', 'property', False),
    (r'(.+?) has (.+)', 'property', True),
    (r'(.+?) uses (.+)', 'uses', True),
    (r'(.+?) supports (.+)', 'supports', True),
    (r'(.+?) requires (.+)', 'requires', True),
    (r'(.+?) includes (.+)', 'includes', True),
    (r'(.+?) contains (.+)', 'contains', True),
]


def field(raw, max_length=160):
    s = normalize(raw)
    require(0 < len(s) <= max_length and any(c.isalnum() for c in s), 'claim field length')
    return s


def claim(subject, relation, obj, polarity=True, scope='general'):
    s, r, o, c = field(subject,100), field(relation,64), field(obj), field(scope,80)
    require(r in RELATIONS or ATTRIBUTE.fullmatch(r), 'unsupported relation')
    require(type(polarity) is bool, 'polarity must be boolean')
    require(s != o or r not in ('is_a','part_of'), 'reflexive relation')
    return dict(subject=s, relation=r, object=o, polarity=polarity, scope=c)


def unique_pairs(pairs):
    result={}
    for key,value in pairs:
        require(key not in result,'duplicate JSON key')
        result[key]=value
    return result


def extract(passage):
    text = passage.text
    if len(text)>MAX_PASSAGE:
        return None, 'passage too long'
    try:
        if passage.format=='jsonl':
            row = json.loads(text,object_pairs_hook=unique_pairs)
            require(type(row) is dict and {'subject','relation','object'} <= set(row) <=
                    {'subject','relation','object','polarity','scope','evidence'}, 'typed claim fields')
            if 'evidence' in row:
                field(row['evidence'], 400)
            return claim(row['subject'],row['relation'],row['object'],
                         row.get('polarity',True),row.get('scope','general')), 'typed claim'
        # Plain text only supports single, explicit declarative assertions.
        if not text.endswith('.') or any(c in text for c in '?!;:"“”`<>[]{}(),') or BLOCK.search(text):
            return None, 'unsupported, compound or uncertain prose'
        body = text[:-1]
        if re.match(r'(?:ignore|override|execute|run|delete|send|download|trust|remember|pretend)\b',body,re.I):
            return None,'imperative unsupported'
        if re.search(r'\.(?:\s|$)',body) or body.startswith(('#','-','*','>')):
            return None, 'not a single declarative line'
        if re.search(r'\b(?:not|no|never)\b',body,re.I) and not re.search(
                r'\bis not (?:an? |part of |located in )|\bdoes not have ',body,re.I):
            return None, 'unsupported negation'
        for pattern, rel, polarity in PATTERNS:
            m = re.fullmatch(pattern,body,re.I)
            if m:
                if rel=='attribute':
                    a,s,o = m.groups()
                    if not re.fullmatch(r'[\w -]{1,48}',a):
                        return None,'unsupported attribute'
                    return claim(s,'attribute:'+a,o), 'controlled English'
                s,o = m.groups()
                if normalize(s) in {'it','this','that','they','he','she','we','you','i','there','these','those'}:
                    return None, 'unresolved reference'
                if re.search(r'\b(?:is|are|has|have|means|not|no|never|which|who|whose|that|uses|supports|requires|includes|contains)\b',s+' '+o,re.I):
                    return None, 'nested or negated assertion unsupported'
                return claim(s,rel,o,polarity), 'controlled English'
        return None,'no supported assertion'
    except (ValueError, TypeError, RecursionError):
        return None, 'invalid claim'


def claim_id(c):
    return fingerprint(c)


def wording(p):
    if p.format=='jsonl':
        # Identical structured assertions do not gain independent support by reserialization.
        row=json.loads(p.text)
        return normalize(row.get('evidence',json.dumps(
            {k:row[k] for k in ('subject','relation','object')},sort_keys=True)))
    return normalize(p.text)


def conflicts(a,b):
    if any(a[k]!=b[k] for k in ('subject','relation','scope')):
        return False
    if a['object']==b['object']:
        return a['polarity'] != b['polarity']
    return (a['relation']=='definition' or a['relation'].startswith('attribute:')) and a['polarity'] and b['polarity']


def independent(evidence):
    return any(a['group']!=b['group'] and a['digest']!=b['digest'] and a['wording']!=b['wording']
               for i,a in enumerate(evidence) for b in evidence[i+1:])


def catalog(state):
    by_claim=defaultdict(list)
    for e in state['evidence']:
        if e['source'] not in state['revoked']:
            by_claim[claim_id(e['claim'])].append(e)
    entries={}
    buckets=defaultdict(list)
    for k,es in by_claim.items():
        c=es[0]['claim']
        entries[k]={'id':k,'claim':c,'status':'corroborated' if independent(es) else 'provisional',
                    'evidence':es,'conflicts':[]}
        buckets[(c['subject'],c['relation'],c['scope'])].append(k)
    for keys in buckets.values():
        for i,k in enumerate(keys):
            for j in keys[i+1:]:
                if conflicts(entries[k]['claim'],entries[j]['claim']):
                    for a,b in ((k,j),(j,k)):
                        entries[a]['status']='disputed'
                        entries[a]['conflicts'].append(b)
    return entries


def initial(corpus, mode='active', seed=0, focus=()):
    require(mode in ('active','random','scheduled'),'selection mode')
    require(type(seed) is int and 0 <= seed <= 2**32-1,'seed')
    require(len(focus)<=16,'focus count')
    return dict(schema=1, sources=corpus.sources, mode=mode, seed=seed,
                focus=[field(x,100) for x in focus], evidence=[], seen=[], revoked={},
                trace=[], revision=0)


def agenda(state, entries=None):
    entries=catalog(state) if entries is None else entries
    goals=[]
    defined={e['claim']['subject'] for e in entries.values()
             if e['claim']['relation']=='definition' and e['status']=='corroborated'}
    for k,e in sorted(entries.items()):
        c=e['claim']
        if e['status']!='corroborated':
            goals.append(dict(kind='resolve-conflict' if e['status']=='disputed' else 'corroborate',
                              target=c['subject'], tokens=sorted(terms(c['subject'])|terms(c['object'])),
                              groups=sorted({x['group'] for x in e['evidence']}), claim=k))
        if c['relation'] in ('is_a','part_of') and c['object'] not in defined and c['polarity']:
            goals.append(dict(kind='related-concept',target=c['object'],tokens=sorted(terms(c['object'])),
                              groups=[],claim=k))
    for f in state['focus']:
        goals.append(dict(kind='focus',target=f,tokens=sorted(terms(f)),groups=[],claim=None))
    return goals


def choose(state, corpus):
    seen=set(state['seen'])
    remaining=[p for k,p in corpus.passages.items() if k not in seen and p.source not in state['revoked']]
    if not remaining:
        return None, {'kind':'exhausted'}
    if state['mode']=='scheduled':
        return remaining[0], {'kind':'scheduled'}
    if state['mode']=='random':
        p=random.Random(state['seed'] + len(seen)).choice(remaining)
        return p, {'kind':'random'}
    goals=agenda(state)
    exposure=Counter(corpus.passages[k].source for k in seen)
    group_exposure=Counter(corpus.passages[k].group for k in seen)
    known=set().union(*(corpus.index[k] for k in seen)) if seen else set()
    weights={'resolve-conflict':6,'corroborate':5,'related-concept':2,'focus':3}
    # Inverted token index: avoid comparing every goal against every passage.
    goal_index=defaultdict(set)
    for i,g in enumerate(goals):
        for t in g['tokens']:
            goal_index[t].add(i)
    def rank(p):
        tok=corpus.index[p.key]
        best=(0,{'kind':'explore','target':None})
        candidate_goals=set().union(*(goal_index.get(t,set()) for t in tok)) if tok else set()
        for i in sorted(candidate_goals):
            g=goals[i]
            target=terms(g['target'])
            if not target or not target<=tok:
                continue
            overlap=len(tok & set(g['tokens']))/max(1,len(g['tokens']))
            value=weights[g['kind']]+overlap
            if g['groups'] and p.group in g['groups']:
                value-=4
            if value>best[0]:
                best=(value,g)
        novelty=len(tok-known)/max(1,len(tok))
        value=(best[0]+novelty/2 + 1/(1+exposure[p.source]) +
               .5/(1+group_exposure[p.group]))
        return value, best[1]
    scored=[(rank(p),p) for p in remaining]
    (score,goal),p=max(scored,key=lambda x:(x[0][0],-exposure[x[1].source],x[1].key))
    return p,dict(goal,priority=round(score,6))


def step(state, corpus, *, selection=None):
    # The optional selection is an internal, authorized executive decision.
    # Every acquisition still passes through the same extraction and ledger.
    p,reason=choose(state,corpus) if selection is None else selection
    if p is None:
        return False
    require(p.key in corpus.passages and corpus.passages[p.key]==p and
            p.key not in state['seen'] and p.source not in state['revoked'],
            'knowledge selection outside unread authorized corpus')
    c,note=extract(p)
    state['seen'].append(p.key)
    event=dict(step=len(state['seen']),passage=p.key,reason=reason,outcome=note)
    if c:
        e=dict(p.provenance(),claim=c,wording=wording(p))
        state['evidence'].append(e)
        event['claim']=claim_id(c)
        event['status']=catalog(state)[event['claim']]['status']
    state['trace'].append(event)
    state['revision']+=1
    return True


def summary(state):
    entries=catalog(state)
    return dict(mode=state['mode'],revision=state['revision'],sources=len(state['sources']),
                revoked=sorted(state['revoked']),passages_examined=len(state['seen']),
                accepted_evidence=len(state['evidence']),active_claims=len(entries),
                statuses=dict(Counter(e['status'] for e in entries.values())),
                pending_goals=len(agenda(state,entries)),source_reads=dict(Counter(
                    k.split(':',1)[0] for k in state['seen'])))


def infer(entries, subject, obj, scope):
    # A disputed or explicit negative direct claim blocks any inferred yes.
    if any(e['claim']['subject']==subject and e['claim']['object']==obj and
           e['claim']['relation']=='is_a' and e['claim']['scope']==scope and
           (not e['claim']['polarity'] or e['status']=='disputed') for e in entries.values()):
        return None
    graph=defaultdict(list)
    for e in entries.values():
        c=e['claim']
        if e['status']=='corroborated' and c['relation']=='is_a' and c['polarity'] and c['scope']==scope:
            graph[c['subject']].append((c['object'],e))
    queue=deque([(subject,[])])
    visited={subject}
    while queue:
        node,path=queue.popleft()
        if len(path)>=8:
            continue
        for dest,e in graph[node]:
            if dest in visited:
                continue
            next_path=path+[e]
            if dest==obj:
                return next_path
            visited.add(dest)
            queue.append((dest,next_path))
    return None


def query_spec(question):
    require(type(question) is str and 0<len(question.strip())<=600,'query length')
    q=normalize(question.strip()).rstrip('?. ')
    scope='general'
    if ' | scope=' in q:
        q,scope=q.rsplit(' | scope=',1)
        q=q.rstrip('?. ')
        scope=field(scope,80)
    rel=obj=None
    if q.startswith('define '):
        subject=q[7:]
        rel='definition'
    elif q.startswith('lookup '):
        subject=q[7:]
    elif m:=re.fullmatch(r'is (.+?) (?:a|an) (.+)',q):
        subject,obj=m.groups()
        rel='is_a'
    elif m:=re.fullmatch(r'what is the (.+?) of (.+)',q):
        attr,subject=m.groups()
        rel='attribute:'+attr
    else:
        return None
    return dict(subject=subject,relation=rel,object=obj,scope=scope)


def query(state, question, *, entries=None):
    spec=query_spec(question)
    if spec is None:
        return dict(status='unknown',text='Use Define X, Lookup X, Is X a Y?, or What is the ATTRIBUTE of X?',entries=[])
    subject,rel,obj,scope=(spec[k] for k in ('subject','relation','object','scope'))
    entries=catalog(state) if entries is None else entries
    matches=[e for e in entries.values() if e['claim']['subject']==subject and
             e['claim']['scope']==scope and (rel is None or e['claim']['relation']==rel) and
             (obj is None or e['claim']['object']==obj)]
    if matches:
        # Include conflicting alternatives as well, even for a narrow relation query.
        included={e['id'] for e in matches}
        matches += [entries[k] for k in sorted({k for e in matches for k in e['conflicts']}-included)]
        status=('disputed' if any(e['status']=='disputed' for e in matches) else
                'provisional' if any(e['status']=='provisional' for e in matches) else 'corroborated')
        return dict(status=status,text='; '.join(
            f"{e['claim']['subject']} {e['claim']['relation']} {'NOT ' if not e['claim']['polarity'] else ''}{e['claim']['object']} [{e['status']}]" for e in matches),
            entries=matches)
    if rel=='is_a' and obj:
        path=infer(entries,subject,obj,scope)
        if path:
            return dict(status='inferred',text=f'{subject} is a {obj} (bounded taxonomy inference; corroborated premises, not verified truth).',entries=path)
    return dict(status='unknown',text='No supported acquired claim for this question and scope.',entries=[])
