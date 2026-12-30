"""Per-conversation event memory and reversible typed observations."""
from collections import defaultdict
from .core import require

MAX_EVENTS=192
MAX_PATTERNS=12
MAX_ALIASES=24


def new():
    return dict(schema=1,focus=[],topics=[],active_pattern=None,last_query=None,
                pending=None,events=[],undone=[],aliases={})


def display(name):
    return 'you' if name=='@you' else name


def plural(unit,n):
    if n==1:return unit
    if unit.endswith('y') and len(unit)>1 and unit[-2] not in 'aeiou':return unit[:-1]+'ies'
    if unit.endswith(('ch','sh','x','z','ss')):return unit+'es'
    return unit+'s'


def active(d):
    undone=set(d['undone'])
    return [e for e in d['events'] if e['id'] not in undone]


def replay(d):
    relations=defaultdict(dict)
    accounts={};patterns={};changes={}
    for e in active(d):
        f=e['frame'];intent=f['intent']
        if intent=='relation_set':
            for sub in f['subjects']:
                k=(sub,f['slot'])
                if f['replace']:relations[k]={}
                relations[k].setdefault(f['value'],[]).append(e)
        elif intent=='quantity_set':
            k=(f['owner'],f['unit'])
            accounts[k]=dict(total=f['amount'],evidence=[e],deltas=[])
        elif intent=='quantity_delta':
            k=(f['owner'],f['unit'])
            a=accounts[k];delta=f['sign']*f['amount']
            a['total']+=delta;a['evidence'].append(e);a['deltas'].append((e['id'],delta))
            changes[e['id']]=(k,f['sign'])
        elif intent=='quantity_correct':
            i=f['event']
            k,sign=changes[i];a=accounts[k]
            old=next(delta for index,delta in a['deltas'] if index==i)
            value=f['amount']*sign
            a['total']+=value-old
            a['deltas']=[(index,value if index==i else delta) for index,delta in a['deltas']]
            a['evidence'].append(e)
        elif intent=='pattern_start':
            patterns.setdefault(f['name'],dict(rows={},arity=None,conflicts={}))
        elif intent=='observation':
            p=patterns[f['name']]
            key=tuple(f['x'])
            p['arity']=len(key)
            if f['replace']:p['rows'][key]={}
            p['rows'].setdefault(key,{}).setdefault(f['y'],[]).append(e)
    return dict(relations=dict(relations),accounts=accounts,patterns=patterns,changes=changes)


def append(d,frame,turn,raw):
    require(len(d['events'])<MAX_EVENTS,'dialogue event capacity')
    d['events'].append(dict(id=len(d['events'])+1,turn=turn,raw=raw,frame=frame))


def event_evidence(events):
    return list(dict.fromkeys('Turn '+str(e['turn'])+': '+e['raw'] for e in events))[-30:]


def focus(d,subjects,topic=None):
    if subjects:
        names=list(dict.fromkeys(subjects))
        if len(names)<=4:d['focus']=names
    if topic:
        current={'kind':topic,'focus':list(d['focus']),'pattern':d['active_pattern']}
        if not d['topics'] or d['topics'][-1]!=current:
            d['topics'].append(current)
            d['topics']=d['topics'][-12:]


def previous(d):
    if len(d['topics'])<2:return None
    d['topics'].pop();t=d['topics'][-1]
    d['focus']=list(t['focus']);d['active_pattern']=t['pattern']
    d['last_query']=None
    return t
