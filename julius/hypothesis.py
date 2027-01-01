"""Counterfactual source-group reasoning over committed acquired evidence.

A world excludes a bounded set of source groups without modifying knowledge.
No hypothetical observation is acquired, and no group is judged unreliable.
"""
from collections import defaultdict, deque
from itertools import combinations
from . import knowledge
from .core import canonical, fingerprint, require
from .targeted_inquiry import spec_for, snapshot_after

FORMAT='julius-source-hypotheses-v1'
MAX_HYPOTHESES=8
MAX_GROUPS=10
MAX_CLAIMS=64
MAX_EVIDENCE=160
MAX_WITHDRAWALS=2
MAX_DEPTH=8  # same bound as knowledge.infer


def request(question,withdrawals=2):
    require(type(question) is str and 0<len(question.strip())<=600 and spec_for(question) is not None,
            'hypothesis requires a supported typed knowledge question')
    require(type(withdrawals) is int and 1<=withdrawals<=MAX_WITHDRAWALS,'hypothesis withdrawal bound')
    return dict(question=question,withdrawals=withdrawals)


def distances(graph, origin):
    """Distances through all observed positive edges, not just undisputed ones."""
    result={origin:0}; queue=deque([origin])
    while queue:
        node=queue.popleft(); depth=result[node]
        if depth>=MAX_DEPTH:continue
        for other in graph.get(node,()):
            if other not in result:
                result[other]=depth+1;queue.append(other)
    return result


def relevant(k,spec):
    """Conservative query slice, including latent paths exposed by withdrawal.

    All conflicts for direct answers or potential bounded taxonomy edges stay
    together. A removed group cannot create an unobserved positive edge.
    The original evidence order is preserved for the native BFS and catalog.
    """
    active=[e for e in k['evidence'] if e['source'] not in k['revoked'] and e['claim']['scope']==spec['scope']]
    subject,rel,obj=spec['subject'],spec['relation'],spec['object']
    if rel!='is_a':
        return [e for e in active if e['claim']['subject']==subject and
                (rel is None or e['claim']['relation']==rel)]
    edges=set()
    for e in active:
        c=e['claim']
        if c['relation']=='is_a' and c['polarity']:edges.add((c['subject'],c['object']))
    forward=defaultdict(set); backward=defaultdict(set)
    for a,b in edges:forward[a].add(b);backward[b].add(a)
    f=distances(forward,subject); b=distances(backward,obj)
    cone={(a,z) for a,z in edges if a in f and z in b and f[a]+1+b[z]<=MAX_DEPTH}
    cone.add((subject,obj)) # includes a direct explicit negative, even if no positive edge exists
    return [e for e in active if e['claim']['relation']=='is_a' and
            (e['claim']['subject'],e['claim']['object']) in cone]


def measure(result,spec,claims):
    """Compact outcome, independent of which equally valid path BFS found."""
    for e in result['entries']:claims[e['id']]=e['claim']
    if result['status']=='inferred':
        inferred=knowledge.claim(spec['subject'],'is_a',spec['object'],True,spec['scope'])
        key=knowledge.claim_id(inferred);claims[key]=inferred
        rows=[dict(claim=key,status='inferred')]
    else:
        rows=sorted((dict(claim=e['id'],status=e['status']) for e in result['entries']),
                    key=lambda e:e['claim'])
    return dict(status=result['status'],conclusions=rows)


def minimal(rows):
    """Inclusion-minimal assumptions producing this exact observed outcome.

    No monotonicity assumption: a larger withdrawal can restore or change a
    conclusion again. Only exhaustively enumerated worlds are compared.
    """
    kept=[]
    for row in rows:
        if not any(set(prior)<=set(row) for prior in kept):kept.append(row)
    return kept


def evaluate(k,question,withdrawals=2):
    req=request(question,withdrawals); spec=spec_for(question)
    evidence=relevant(k,spec)
    groups=sorted({e['group'] for e in evidence})
    keys={knowledge.claim_id(e['claim']) for e in evidence}
    anchor=fingerprint(k)
    base=dict(format=FORMAT,question=req['question'],withdrawals=withdrawals,
              knowledge_anchor=anchor,slice_anchor=fingerprint(evidence),coverage=dict(relevant_groups=len(groups),relevant_claims=len(keys),
                relevant_evidence=len(evidence),acquired_passages=len(k['seen']),
                groups_limit=MAX_GROUPS,claims_limit=MAX_CLAIMS,evidence_limit=MAX_EVIDENCE),
              assumptions='withdraw_source_groups_from_acquired_snapshot_only')
    # Never truncate a relevant slice and call the remainder invariant.
    if len(groups)>MAX_GROUPS or len(keys)>MAX_CLAIMS or len(evidence)>MAX_EVIDENCE:
        return anchor,dict(base,status='withheld',classification='capacity_exceeded',
                           reason='Relevant evidence exceeds the exhaustive simulation bound.',
                           worlds=[],outcomes={},claims={},baseline=None,minimum_verdict_change=None,
                           minimum_conclusion_change=None,verdict_invariant=None,conclusions_invariant=None)
    # The slice preserves only query-relevant acquired evidence. Revocations
    # already took effect. Real evidence lists, source catalog and ledger are
    # never mutated, and no model-relative row can enter the catalog.
    claims={};worlds=[];outcomes={};group_sources=defaultdict(set)
    for e in evidence:group_sources[e['group']].add(e['source'])
    for n in range(min(len(groups),withdrawals)+1):
        for removed in combinations(groups,n):
            excluded=set(removed)
            filtered=dict(k,evidence=[e for e in evidence if e['group'] not in excluded])
            result=knowledge.query(filtered,question)
            assessment=measure(result,spec,claims)
            key=fingerprint(assessment)
            row=dict(withdrawn=list(removed),outcome=key,query_anchor=fingerprint(result),
                     premise_claims=sorted({e['id'] for e in result['entries']}))
            worlds.append(row)
            outcomes.setdefault(key,dict(assessment=assessment,world_count=0,assumptions=[]))
            outcomes[key]['world_count']+=1;outcomes[key]['assumptions'].append(row['withdrawn'])
    baseline=worlds[0]['outcome'];baseline_claims=[c['claim'] for c in outcomes[baseline]['assessment']['conclusions']]
    # Group worlds by complete outcome; preserve all counterfactual outcomes,
    # including unknown and disputed, rather than electing a winning one.
    for outcome in outcomes.values():outcome['minimal_assumptions']=minimal(outcome.pop('assumptions'))
    verdict_changes=[len(w['withdrawn']) for w in worlds if w['outcome']!=baseline]
    conclusion_changes=[len(w['withdrawn']) for w in worlds if
        [c['claim'] for c in outcomes[w['outcome']]['assessment']['conclusions']]!=baseline_claims]
    classification=('no_relevant_evidence' if not evidence else 'sensitive' if verdict_changes else 'invariant_within_bound')
    return anchor,dict(base,status='recorded',classification=classification,
                       groups=[dict(group=g,sources=sorted(group_sources[g])) for g in groups],
                       worlds=worlds,outcomes=outcomes,claims=claims,baseline=baseline,
                       minimum_verdict_change=min(verdict_changes,default=None),
                       minimum_conclusion_change=min(conclusion_changes,default=None),
                       verdict_invariant=not verdict_changes if evidence else None,
                       conclusions_invariant=not conclusion_changes if evidence else None)


def verify(state):
    """Replay every completed simulation against its actual historical snapshot."""
    missions=[m for m in state['missions'].values() if m['request']['kind']=='hypothesis']
    require(len(missions)<=MAX_HYPOTHESES,'hypothesis mission capacity')
    for m in missions:
        r=m['request']
        require(set(r)=={'id','kind','question','withdrawals'} and
                request(r['question'],r['withdrawals'])=={k:r[k] for k in ('question','withdrawals')},
                'hypothesis request integrity')
        if m['status']=='pending':continue
        k=snapshot_after(state,m['completed_at']-1)
        anchor,result=evaluate(k,r['question'],r['withdrawals'])
        require(m['source_anchor']==anchor and canonical(m['result'])==canonical(result),
                'hypothesis replay mismatch')
    return True


def history(state):
    rows=[]
    for m in sorted(state['missions'].values(),key=lambda m:m['sequence']):
        if m['request']['kind']!='hypothesis':continue
        row=dict(id=m['request']['id'],status=m['status'],question=m['request']['question'])
        if m['status']=='complete':
            result=m['result'];row.update(completed_at=m['completed_at'],receipt=m['receipt'],
                knowledge_anchor=result['knowledge_anchor'],classification=result['classification'],
                worlds=len(result['worlds']),minimum_verdict_change=result['minimum_verdict_change'],
                minimum_conclusion_change=result['minimum_conclusion_change'],
                stale=result['knowledge_anchor']!=fingerprint(state['knowledge']))
        rows.append(row)
    return dict(missions=rows,remaining=MAX_HYPOTHESES-len(rows))


def describe(view):
    rows=view['missions'];finished=[r for r in rows if r['status']=='complete']
    if not finished:return f"No completed source-group hypothesis missions ({len(rows)} queued)."
    r=finished[-1]
    stale=' The acquired snapshot has changed since this simulation.' if r['stale'] else ''
    return (f"{len(finished)} completed source-group hypothesis missions. Latest: {r['id']}; "
            f"{r['classification']}; {r['worlds']} modeled worlds. "
            "These are conditional simulations, not observations or source-reliability judgments."+stale)


def portfolio(state,limit=2):
    """Propose new questions from actual acquired memory and inquiry goals.

    This is a read-only, pre-simulation policy. It cannot fabricate observations,
    dispatch itself, or repeatedly admit the same question/evidence slice.
    """
    from .targeted_inquiry import goals
    from .unified import MAX_MISSIONS
    require(type(limit) is int and 1<=limit<=MAX_HYPOTHESES,'hypothesis admission limit')
    k=state['knowledge'];prior=[m for m in state['missions'].values() if m['request']['kind']=='hypothesis']
    pending={canonical(spec_for(m['request']['question'])) for m in prior if m['status']=='pending'}
    completed={(canonical(spec_for(m['request']['question'])),m['result']['slice_anchor']) for m in prior if m['status']=='complete' and m['request']['withdrawals']==MAX_WITHDRAWALS}
    capacity=min(MAX_HYPOTHESES-len(prior),MAX_MISSIONS-len(state['missions']))
    rank_order={'disputed':4,'unknown':3,'inferred':3,'corroborated':2,'provisional':1}
    proposals=[];skips=defaultdict(int)
    names=set(state['missions'])
    for g in goals(state):
        spec=g['spec'];key=canonical(spec);evidence=relevant(k,spec)
        group_n=len({e['group'] for e in evidence});claim_n=len({knowledge.claim_id(e['claim']) for e in evidence})
        a=fingerprint(evidence)
        if not evidence:skips['no_relevant_evidence']+=1;continue
        if group_n>MAX_GROUPS or claim_n>MAX_CLAIMS or len(evidence)>MAX_EVIDENCE:skips['capacity_exceeded']+=1;continue
        if key in pending or (key,a) in completed:skips['already_pending_or_tested']+=1;continue
        token='hypothesis-'+fingerprint([spec,a])[:36];name=token;suffix=0
        while name in names:suffix+=1;name=token+'-'+str(suffix)
        names.add(name)
        proposals.append(dict(request=dict(id=name,kind='hypothesis',**request(g['question'])),
                 origin=g['origin'],observed_status=g['assessment']['status'],slice_anchor=a,
                 groups=group_n,claims=claim_n,evidence=len(evidence),
                 rank=[rank_order[g['assessment']['status']],int(g['origin']['kind'] in ('mission','bridge')),group_n]))
    proposals.sort(key=lambda p:(tuple(-x for x in p['rank']),p['request']['id']))
    selected=proposals[:min(limit,capacity)]
    out=dict(knowledge_anchor=fingerprint(k),checkpoint_anchor=fingerprint(state),
             limit=limit,remaining=capacity,eligible=len(proposals),skipped=dict(skips),selected=selected)
    return dict(out,portfolio_anchor=fingerprint(out))
