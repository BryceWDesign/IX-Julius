"""Bounded question-directed acquisition from authorized local sources.

Inquiry uses the corpus lexical index and lexical relation markers to rank
unread passages. It never extracts their claims before committing acquisition through knowledge.step.
Goal generation, evidence changes and source/decision anchors are replayable;
the full selection ranking is verified separately against the pinned host.
"""
from collections import Counter,defaultdict,deque
import re
from . import knowledge
from .knowledge_sources import terms
from .core import canonical, fingerprint, require, ContractError

FORMAT='julius-targeted-inquiry-v1'
MAX_INQUIRY_ACTIONS=64
MAX_RUN_STEPS=32
MAX_GOALS=128
MAX_BRIDGE_DEPTH=3
MAX_BRIDGE_GOALS=8
URGENCY={'disputed':3,'unknown':2,'provisional':1,'corroborated':0,'inferred':0}
ORIGIN={'mission':2,'bridge':2,'memory':1,'related':1}
PURPOSE={'disputed':'compare_conflict','unknown':'seek_evidence',
         'provisional':'seek_independent_support','corroborated':'coverage_audit',
         'inferred':'coverage_audit'}


def info(k,question,entries=None):
    result=knowledge.query(k,question,entries=entries)
    claims=result['entries']
    return dict(status=result['status'],query_anchor=fingerprint(result),
                claim_ids=sorted({e['id'] for e in claims}),
                groups=sorted({p['group'] for e in claims for p in e['evidence']}),
                evidence_count=sum(len(e['evidence']) for e in claims))


def spec_for(question):
    try:
        spec=knowledge.query_spec(question)
    except (ContractError,TypeError):
        return None
    if spec is None or not terms(spec['subject']) or (spec['scope']!='general' and not terms(spec['scope'])):
        return None
    if spec['relation'] and spec['relation'].startswith('attribute:') and not terms(spec['relation'][10:]):
        return None
    if spec['relation']=='is_a' and not terms(spec['object']):
        return None
    return spec


def render_claim(claim,related=False):
    """Generate a supported question, not a new assertion."""
    subject,rel,obj,scope=(claim[k] for k in ('subject','relation','object','scope'))
    if related:
        q='Define '+obj
    elif rel=='definition':
        q='Define '+subject
    elif rel=='is_a':
        q='Is '+subject+' a '+obj+'?'
    elif rel.startswith('attribute:'):
        q='What is the '+rel[10:]+' of '+subject+'?'
    else:
        q='Lookup '+subject
    return q+(' | scope='+scope if scope!='general' else '')


def goals(state,k=None,at=None):
    """Current questions, plus internally generated questions from learned claims."""
    k=state['knowledge'] if k is None else k
    at=state['actions'] if at is None else at
    entries=knowledge.catalog(k)
    rows=[];seen=set()

    def add(question,origin,*,must_match=None,unresolved=False):
        if len(rows)>=MAX_GOALS or not 0<len(question.strip())<=600:
            return
        spec=spec_for(question)
        if spec is None or (must_match is not None and spec!=must_match):
            return
        key=canonical(spec)
        if key in seen:
            return
        evidence=info(k,question,entries)
        if evidence['status'] not in URGENCY or (unresolved and evidence['status'] not in ('unknown','provisional','disputed')):
            return
        seen.add(key)
        rows.append(dict(question=question,spec=spec,origin=origin,
                         purpose=PURPOSE[evidence['status']],assessment=evidence))
        return True

    # Only requests submitted by this logical action are eligible on replay.
    for m in sorted(state['missions'].values(),key=lambda m:m['sequence']):
        q=m['request']
        if m['submitted_at']<=at and q['kind'] in ('semantic','knowledge','hypothesis'):
            completed=m['status']=='complete' and m['completed_at']<=at
            add(q['question'],dict(kind='mission',id=q['id'],
                                    anchor=fingerprint(q),receipt=m['receipt'] if completed else None))
    # Hypothesize intermediate questions from acquired positive taxonomy
    # edges, never from an unread passage. A provisional premise is enough
    # to investigate a bridge, but not enough to assert an inferred answer.
    mission_rows=list(rows)
    edges=defaultdict(list)
    for e in entries.values():
        c=e['claim']
        if c['relation']=='is_a' and c['polarity']:
            edges[c['subject'],c['scope']].append(e)
    for edges_here in edges.values():edges_here.sort(key=lambda e:(-URGENCY.get(e['status'],0),e['id']))
    for parent in mission_rows:
        spec=parent['spec']
        if spec['relation']!='is_a' or len(rows)>=MAX_GOALS:continue
        start,target,scope=spec['subject'],spec['object'],spec['scope']
        frontier=deque([(start,0)]);visited={start};admitted=0
        # Bound both new goal count and explored edge count even if many
        # overlapping or duplicate subquestions are suppressed.
        inspected=0
        while frontier and admitted<MAX_BRIDGE_GOALS and inspected<MAX_GOALS and len(rows)<MAX_GOALS:
            subject,depth=frontier.popleft()
            if depth>=MAX_BRIDGE_DEPTH:continue
            for e in edges.get((subject,scope),()):
                if admitted>=MAX_BRIDGE_GOALS or inspected>=MAX_GOALS or len(rows)>=MAX_GOALS:break
                inspected+=1
                intermediate=e['claim']['object']
                if intermediate in (subject,start,target):continue
                origin=dict(kind='bridge',id=parent['origin']['id'],
                            anchor=fingerprint([parent['origin']['anchor'],e['id']]),
                            receipt=parent['origin']['receipt'],premise=e['id'])
                # First examine the actual intermediate premise.
                premise=dict(subject=subject,relation='is_a',object=intermediate,scope=scope)
                admitted+=bool(add(render_claim(e['claim']),origin,must_match=premise))
                if e['status']=='disputed':continue
                # This is an investigation target, not inferred truth.
                if admitted<MAX_BRIDGE_GOALS and len(rows)<MAX_GOALS:
                    q='Is '+intermediate+' a '+target+'?'+(' | scope='+scope if scope!='general' else '')
                    expected=dict(subject=intermediate,relation='is_a',object=target,scope=scope)
                    admitted+=bool(add(q,origin,must_match=expected))
                if intermediate not in visited:
                    visited.add(intermediate);frontier.append((intermediate,depth+1))
    # The catalog supplies typed subjects and relations; a bounded list of
    # unresolved questions is created without user-authored follow-up prompts.
    ordered=sorted(entries.values(),key=lambda e:(-URGENCY.get(e['status'],0),e['id']))
    for e in ordered:
        if len(rows)>=MAX_GOALS:break
        if e['status'] not in ('disputed','provisional'):continue
        c=e['claim'];relation=c['relation']
        expected=dict(subject=c['subject'],relation=(relation if relation in ('definition','is_a') or
                      relation.startswith('attribute:') else None),
                      object=c['object'] if relation=='is_a' else None,scope=c['scope'])
        add(render_claim(c),dict(kind='memory',id=e['id'],anchor=e['id'],receipt=None),
            must_match=expected,unresolved=True)
    # A discovered category or component gives rise to a different question.
    for e in ordered:
        if len(rows)>=MAX_GOALS:break
        c=e['claim']
        if c['polarity'] and c['relation'] in ('is_a','part_of'):
            expected=dict(subject=c['object'],relation='definition',object=None,scope=c['scope'])
            add(render_claim(c,related=True),dict(kind='related',id=e['id'],anchor=e['id'],receipt=None),
                must_match=expected,unresolved=True)
    return rows


def lexical_index(corpus):
    """Retain relation *lexemes* lost by the existing stop-word tokenizer.

    These markers can be spoofed by prose; they do not identify a typed claim,
    assertion polarity, truth, or answer. Actual extraction happens on commit.
    """
    index={}
    for key,p in corpus.passages.items():
        tokens=set(corpus.index[key]);text=p.text.casefold()
        if re.search(r'\bis_a\b|\bis\s+(?:not\s+)?(?:a|an)\b',text):
            tokens.add('@taxonomy')
        if re.search(r'\bdefinition\b|\bmeans\b|\bis defined as\b',text):
            tokens.add('@definition')
        index[key]=tokens
    return index


def index_anchor(corpus,index=None):
    index=lexical_index(corpus) if index is None else index
    return fingerprint([[key,sorted(index[key])] for key in sorted(index)])

def exposures(k,corpus):
    return (Counter(corpus.passages[p].source for p in k['seen']),
            Counter(corpus.passages[p].group for p in k['seen']))


def match(spec,tokens):
    """Lexical selectivity only: no claim extraction or hidden answer inspection."""
    if not terms(spec['subject'])<=tokens:
        return None
    if spec['scope']!='general' and not terms(spec['scope'])<=tokens:
        return None
    rel=spec['relation']
    if rel and rel.startswith('attribute:'):
        return 3 if terms(rel[10:])<=tokens else None
    if rel=='is_a':
        return 3 if terms(spec['object'])<=tokens else 2 if '@taxonomy' in tokens else 1
    if rel=='definition':
        return 3 if '@definition' in tokens else 1
    return 1


def rank(goal,source,group,relevance,source_counts,group_counts):
    e=goal['assessment']
    return [ORIGIN[goal['origin']['kind']],relevance,URGENCY[e['status']],
            int(group not in e['groups']),-group_counts[group],-source_counts[source]]


def count(state):
    return sum('inquiry' in t for t in state['trace'])


def forecast(state,host):
    """Choose one bounded inquiry from the current snapshot, without mutation."""
    from .unified import MAX_ACTIONS,knowledge_done
    require(state['identity']==host.identity(),'inquiry host identity mismatch')
    k=state['knowledge'];used=count(state)
    left=min(MAX_INQUIRY_ACTIONS-used,MAX_ACTIONS-state['actions'])
    rows=goals(state) if left>0 and not knowledge_done(state) else []
    selected=None;best=None
    available=0;matched=set();pairs=0
    index=lexical_index(host.corpus)
    if rows:
        corpus=host.corpus;seen=set(k['seen'])
        source_counts,group_counts=exposures(k,corpus)
        remaining=[p for p in corpus.passages.values() if p.key not in seen and p.source not in k['revoked']]
        available=len(remaining)
        for i,goal in enumerate(rows):
            for p in remaining:
                relevance=match(goal['spec'],index[p.key])
                if relevance is None:continue
                matched.add(p.key);pairs+=1
                score=rank(goal,p.source,p.group,relevance,source_counts,group_counts)
                order=tuple(-v for v in score)+(i,p.key)
                if best is None or order<best:
                    best=order
                    selected=dict(goal=goal,passage=p.key,source=p.source,group=p.group,rank=score)
    reason=('lifetime_budget' if state['actions']==MAX_ACTIONS else
            'inquiry_budget' if used>=MAX_INQUIRY_ACTIONS else
            'knowledge_complete' if knowledge_done(state) else
            'no_target' if selected is None else 'dispatch')
    return dict(format=FORMAT,action=state['actions'],knowledge_anchor=fingerprint(k),
                index_anchor=index_anchor(host.corpus,index),inquiries_used=used,
                remaining_inquiry_actions=max(0,left),remaining_passages=state['knowledge_total']-len(k['seen']),
                considered_passages=available,candidate_passages=len(matched),candidate_pairs=pairs,
                goals=rows,selected=selected,reason=reason)


def project(state,host):
    view=forecast(state,host)
    return dict(view,checkpoint_anchor=fingerprint(state),authorization='inspection_only',
                plan_anchor=fingerprint(view))


def reason_for(plan):
    return dict(kind='targeted-inquiry',question=plan['selected']['goal']['question'],
                origin=plan['selected']['goal']['origin'],plan_anchor=fingerprint(plan))


def transition(before,after):
    if before['query_anchor']==after['query_anchor']:return 'no_relevant_change'
    if after['status']=='disputed' and before['status']!='disputed':return 'conflict_detected'
    if before['status']=='unknown' and after['status']!='unknown':return 'new_evidence'
    if before['status']!=after['status']:return 'support_status_changed'
    return 'evidence_detail_changed'


def receipt(plan,after):
    selected=plan['selected'];goal=selected['goal']
    current=info(after,goal['question'])
    return dict(format=FORMAT,plan_anchor=fingerprint(plan),index_anchor=plan['index_anchor'],
                selected=selected,before=goal['assessment'],after=current,
                outcome=transition(goal['assessment'],current))


def snapshot_after(state,actions):
    """Reconstruct a knowledge snapshot after exactly this unified action."""
    require(type(actions) is int and 0<=actions<=state['actions'],'inquiry snapshot action')
    k=state['knowledge'];tail=[t['detail']['passage'] for t in state['trace'][actions:] if t['lane']=='knowledge']
    n=len(tail)
    if n:
        require(k['seen'][-n:]==tail and [t.get('passage') for t in k['trace'][-n:]]==tail,
                'inquiry knowledge history suffix')
        removed=set(tail)
        past=dict(k,seen=k['seen'][:-n],trace=k['trace'][:-n],
                  evidence=[e for e in k['evidence'] if e['passage'] not in removed],revision=k['revision']-n)
    else:
        past=k
    anchor=next((t['after'] for t in reversed(state['trace'][:actions]) if t['lane']=='knowledge'),
                state['base_anchors']['knowledge'])
    require(fingerprint(past)==anchor,'inquiry historical knowledge anchor')
    return past


def _digest(x):
    return type(x) is str and len(x)==64 and all(c in '0123456789abcdef' for c in x)


def verify(state):
    """Offline consistency: actual acquired snapshot, goal, transition and receipt."""
    events=[t for t in state['trace'] if 'inquiry' in t]
    require(len(events)<=MAX_INQUIRY_ACTIONS,'inquiry lifetime capacity')
    for t in events:
        r=t['inquiry'];a=t['action'];sel=r['selected'];g=sel['goal']
        require(set(sel)=={'goal','passage','source','group','rank'} and
                t['lane']=='knowledge' and t['scheduling']['eligible']==['knowledge']
                and set(r)=={'format','plan_anchor','index_anchor','selected','before','after','outcome'}
                and r['format']==FORMAT and _digest(r['plan_anchor']) and _digest(r['index_anchor']),
                'inquiry receipt format')
        before,after=snapshot_after(state,a-1),snapshot_after(state,a)
        require(fingerprint(before)==t['before'] and fingerprint(after)==t['after']
                and len(after['seen'])==len(before['seen'])+1 and after['seen'][-1]==sel['passage']==t['detail']['passage'],
                'inquiry acquired passage')
        require(g in goals(state,before,a-1),'inquiry historical goal')
        src=before['sources'].get(sel['source'])
        require(src is not None and sel['passage'].startswith(sel['source']+':')
                and sel['group']==src['group'] and sel['source'] not in before['revoked'],
                'inquiry authorization provenance')
        sc=Counter(p.split(':',1)[0] for p in before['seen'])
        gc=Counter(before['sources'][p.split(':',1)[0]]['group'] for p in before['seen'])
        score=sel['rank']
        require(type(score) is list and len(score)==6 and all(type(v) is int for v in score)
                and score[1] in (1,2,3) and score==rank(g,sel['source'],sel['group'],score[1],sc,gc),
                'inquiry rank bookkeeping')
        k_event=after['trace'][-1]
        require(k_event['reason']==dict(kind='targeted-inquiry',question=g['question'],
                 origin=g['origin'],plan_anchor=r['plan_anchor']) and k_event['outcome']==t['detail']['outcome'],
                'inquiry acquisition receipt continuity')
        expected=info(after,g['question'])
        require(r['before']==g['assessment'] and r['after']==expected
                and r['outcome']==transition(g['assessment'],expected),
                'inquiry evidence transition replay')
    # A targeted knowledge action cannot be relabeled as ordinary by dropping
    # only its unified receipt and its scheduler admission marker.
    n=sum(t['lane']=='knowledge' for t in state['trace'])
    suffix=state['knowledge']['trace'][-n:] if n else []
    tagged=[e for e in suffix if e.get('reason',{}).get('kind')=='targeted-inquiry']
    require(len(tagged)==len(events) and [e['passage'] for e in tagged]==[t['detail']['passage'] for t in events],
            'inquiry acquisition inventory')
    return True


def audit(state,host):
    """Full host-bound replay: recompute ranking and re-extract each passage."""
    require(state['identity']==host.identity(),'inquiry audit host mismatch')
    from copy import deepcopy
    records=[]
    for t in state['trace']:
        if 'inquiry' not in t:continue
        i=t['action']-1;before=snapshot_after(state,i)
        historical=dict(state,knowledge=before,actions=i,trace=state['trace'][:i])
        p=forecast(historical,host)
        r=t['inquiry']
        require(p['reason']=='dispatch' and fingerprint(p)==r['plan_anchor']
                and p['selected']==r['selected'] and p['index_anchor']==r['index_anchor'],
                'inquiry host ranking replay')
        replay=deepcopy(before)
        passage=host.corpus.passages[p['selected']['passage']]
        require(knowledge.step(replay,host.corpus,selection=(passage,reason_for(p)))
                and fingerprint(replay)==t['after'] and receipt(p,replay)==r,
                'inquiry host acquisition replay')
        records.append(dict(action=t['action'],passage=passage.key,plan_anchor=r['plan_anchor']))
    return dict(format=FORMAT,checkpoint_anchor=fingerprint(state),verified_actions=len(records),
                index_anchor=index_anchor(host.corpus),records=records)


def history(state):
    events=[dict(action=t['action'],**t['inquiry']) for t in state['trace'] if 'inquiry' in t]
    return dict(format=FORMAT,checkpoint_anchor=fingerprint(state),actions=len(events),
                remaining=max(0,MAX_INQUIRY_ACTIONS-len(events)),history=events)


def describe(view):
    events=view['history']
    if not events:return 'No committed targeted inquiries. An authorized foreground inquiry is required.'
    last=events[-1]
    return (f"Committed inquiries: {len(events)}. Remaining lifetime allowance: {view['remaining']}. "
            f"Last question: {last['selected']['goal']['question']}. "
            f"Evidence status at that action: {last['before']['status']} to {last['after']['status']}; "
            f"{last['outcome'].replace('_',' ')}. These are local evidence-relative assessments, not proof of truth.")
