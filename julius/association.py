"""Bounded evidence-linked associative retrieval and working memory.

A path is an association, not a logical entailment. Only positive, corroborated
claims in one scope can form a path. Reinforcement changes retrieval order, not
truth status. This module cannot acquire sources, execute text, or dispatch.
"""
from collections import defaultdict, deque
from . import knowledge
from .core import canonical, fingerprint, require

MAX_HOPS = 4
MAX_EDGE_VISITS = 1024
MAX_ACTIVE = 16
MAX_STRENGTH = 8
DECAY_INTERVAL = 4
REINFORCE = 2
FORMAT = 'julius-association-memory-v1'


def request(cue, target, scope='general', max_hops=MAX_HOPS):
    cue, target = knowledge.field(cue,160), knowledge.field(target,160)
    require(cue != target, 'distinct association endpoints required')
    require(type(max_hops) is int and 1 <= max_hops <= MAX_HOPS, 'association hop limit')
    return dict(cue=cue, target=target, scope=knowledge.field(scope,80), max_hops=max_hops)


def empty():
    return dict(format=FORMAT, links={})


def effective(memory, at):
    """Logical action decay. Peeks do not change the persisted memory."""
    links = {}
    for key, record in memory['links'].items():
        strength = record['strength'] - (at-record['last_action'])//DECAY_INTERVAL
        if strength > 0:
            links[key] = dict(strength=strength, last_action=record['last_action'])
    return links


def evidence_pair(entry):
    # Return exactly a pair satisfying the existing corroboration rule. No
    # full source text or raw untrusted instructions are included in a path.
    es = sorted(entry['evidence'], key=lambda e:(e['source'],e['passage']))
    for i,a in enumerate(es):
        for b in es[i+1:]:
            if knowledge.independent([a,b]):
                return [{k:e[k] for k in ('source','group','digest','passage','line','start','end')} for e in (a,b)]
    raise ValueError('corroborated association lacks independent support')


def retrieve(entries, query, active, *, budget=MAX_EDGE_VISITS):
    """Shortest encountered path, with activation-ranked neighbors at each hop.

    Reverse traversal is explicitly flagged. It does not reverse the meaning
    of an assertion. Negative, disputed and provisional links never authorize
    a connection, even when highly activated. A visit limit is counted on
    all examined adjacency edges (including cycles). No path is asserted
    from a partial search.
    """
    require(type(budget) is int and 1 <= budget <= MAX_EDGE_VISITS, 'association edge budget')
    cue,target,scope,hops = (query[k] for k in ('cue','target','scope','max_hops'))
    graph = defaultdict(list)
    excluded = 0
    for key,entry in entries.items():
        c=entry['claim']
        if c['scope'] != scope:
            continue
        if entry['status'] != 'corroborated' or not c['polarity']:
            excluded += 1
            continue
        graph[c['subject']].append((c['object'],key,'forward'))
        if c['object'] != c['subject']:
            graph[c['object']].append((c['subject'],key,'reverse'))
    for edges in graph.values():
        edges.sort(key=lambda e:(-active.get(e[1],{}).get('strength',0),e[0],e[1],e[2]))
    queue = deque([(cue,[])])
    seen = {cue}
    visits=0
    def output(status,path,limited):
        proof=[]
        for origin,dest,key,direction in path:
            entry=entries[key]
            proof.append(dict(claim_id=key,claim=entry['claim'],direction=direction,
                              origin=origin,destination=dest,evidence=evidence_pair(entry),
                              activation=active.get(key,{}).get('strength',0)))
        return dict(status=status, interpretation='typed association; not entailment',
                    path=proof, edge_visits=visits, excluded_claims=excluded,
                    search_limited=limited, active_links_used=sum(p['activation']>0 for p in proof))
    while queue:
        node,path=queue.popleft()
        if len(path)>=hops:
            continue
        for dest,key,direction in graph[node]:
            if visits>=budget:
                return output('withheld',[],True)
            visits+=1
            if dest in seen:
                continue
            nxt=path+[(node,dest,key,direction)]
            if dest==target:
                return output('linked',nxt,False)
            seen.add(dest)
            queue.append((dest,nxt))
    return output('unknown',[],False)


def advance(memory, result, at):
    """Reinforce only the path actually returned by this committed retrieval."""
    active = effective(memory,at)
    # Preserve the original decay clock for unreinforced links.
    updated = {key:dict(memory['links'][key]) for key in active}
    for edge in result['path']:
        key = edge['claim_id']
        updated[key] = dict(strength=min(MAX_STRENGTH,active.get(key,{}).get('strength',0)+REINFORCE),
                            last_action=at)
    ranks=sorted(updated,key=lambda k:(-(updated[k]['strength']-(at-updated[k]['last_action'])//DECAY_INTERVAL),
                                      -updated[k]['last_action'],k))
    return dict(format=FORMAT,links={k:updated[k] for k in ranks[:MAX_ACTIVE]})


def evaluate(kstate, memory, query, at, *, entries=None, knowledge_anchor=None):
    """Run a pure retrieval against one authorized knowledge snapshot."""
    if entries is None:
        entries=knowledge.catalog(kstate)
    active=effective(memory,at)
    # Cached activation that no longer has corroboration is never usable.
    active={k:r for k,r in active.items() if k in entries and entries[k]['status']=='corroborated'
            and entries[k]['claim']['polarity']}
    result=retrieve(entries,query,active)
    supported=dict(format=FORMAT,links={k:r for k,r in memory['links'].items() if k in active})
    after=advance(supported,result,at)
    ka=fingerprint(kstate) if knowledge_anchor is None else knowledge_anchor
    ma=fingerprint(memory)
    source=fingerprint([ka,ma,at])
    result.update(query=query,knowledge_anchor=ka,memory_before=ma,
                  memory_after=fingerprint(after),action=at)
    return source,result,after


def peek(state, query):
    """Read-only CLI/chat query; same knowledge and logical clock as missions."""
    from .unified import knowledge_done
    memory=state.get('association_memory',empty())
    if not knowledge_done(state):
        return dict(status='withheld',reason='Knowledge acquisition is not complete.',
                    checkpoint_anchor=fingerprint(state),committed=False)
    source,result,_=evaluate(state['knowledge'],memory,query,state['actions']+1)
    # A preview reports only what actually exists.
    del result['memory_after']
    result.update(checkpoint_anchor=fingerprint(state),source_anchor=source,committed=False)
    return result


def view(state):
    memory=state.get('association_memory',empty())
    active=effective(memory,state['actions']+1)
    return dict(format=FORMAT,anchor=fingerprint(memory),active_links=len(active),
                stored_links=len(memory['links']),capacity=MAX_ACTIVE,decay_interval=DECAY_INTERVAL,
                checkpoint_anchor=fingerprint(state))


def verify(state):
    """Re-evaluate completed association missions and activation from scratch.

    Association missions are admitted only once knowledge is exhausted. There
    is no later knowledge write in this runtime, so that pinned final catalog
    is the exact catalog available at every association action. Replay binds
    each path, provenance, result, action and memory transition. It cannot
    authenticate a history against arbitrary whole-checkpoint replacement.
    """
    associated=[m for m in state['missions'].values() if m['request']['kind']=='association']
    for m in associated:
        raw=m['request'];query=request(raw['cue'],raw['target'],raw['scope'],raw['max_hops'])
        require(canonical(raw)==canonical(dict(id=raw['id'],kind='association',**query)),
                'noncanonical association request')
    missions=[m for m in associated if m['status']=='complete']
    if not missions:
        require('association_memory' not in state,'unearned association memory')
        return True
    from .unified import knowledge_done
    require(knowledge_done(state),'association mission before acquisition complete')
    require('association_memory' in state,'missing association memory')
    entries=knowledge.catalog(state['knowledge'])
    ka=fingerprint(state['knowledge'])
    memory=empty()
    last_knowledge=max((t['action'] for t in state['trace'] if t['lane']=='knowledge'),default=0)
    for m in sorted(missions,key=lambda m:m['completed_at']):
        raw=m['request'];query=request(raw['cue'],raw['target'],raw['scope'],raw['max_hops'])
        at=m['completed_at']
        require(type(at) is int and last_knowledge < at <= state['actions'],'association logical time')
        source,result,memory=evaluate(state['knowledge'],memory,query,at,entries=entries,knowledge_anchor=ka)
        require(source==m['source_anchor'] and canonical(result)==canonical(m['result']),
                'association result or provenance mismatch')
    require(canonical(memory)==canonical(state['association_memory']),'association memory replay mismatch')
    return True


def describe(result):
    if result['status']=='linked':
        def label(e):
            c=e['claim']
            return f"{e['origin']} --{c['relation']} ({e['direction']})--> {e['destination']}"
        return ' | '.join(map(label,result['path']))+'. Corroborated association, not a logical proof.'
    if result['status']=='withheld':
        return result.get('reason','Association search reached its edge budget; no connection asserted.')
    return 'No corroborated association found within the requested scope and hop limit.'
