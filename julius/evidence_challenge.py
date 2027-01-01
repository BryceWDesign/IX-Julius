"""Hypothesis-guided local evidence acquisition, not simulated observations.

Rank acquired premise questions by contrasts across exact source-withdrawal
worlds, then match only lexical cues in unread authorized passages. Every
selected passage passes through the ordinary native knowledge extractor.
"""
from collections import defaultdict, Counter
from .core import canonical, fingerprint, require
from . import knowledge, hypothesis, targeted_inquiry as inquiry

FORMAT='julius-evidence-challenge-v1'
MAX_CHALLENGE_ACTIONS=16
MAX_RUN_STEPS=8


def parent(state,name,at=None):
    at=state['actions'] if at is None else at
    require(type(name) is str and name in state['missions'],'challenge hypothesis ID')
    m=state['missions'][name]
    require(m['request']['kind']=='hypothesis' and m['status']=='complete' and
            m['completed_at']<=at,'challenge requires a completed hypothesis')
    return dict(id=name,receipt=m['receipt'],question=m['request']['question'],
                withdrawals=m['request']['withdrawals'],completed_at=m['completed_at'])


def summarize(result):
    baseline=result['outcomes'][result['baseline']]['assessment'] if result['baseline'] is not None else None
    return dict(simulation_anchor=fingerprint(result),knowledge_anchor=result['knowledge_anchor'],
                slice_anchor=result['slice_anchor'],classification=result['classification'],
                status=result['status'],baseline=baseline,worlds=len(result['worlds']),
                distinct_outcomes=len(result['outcomes']),
                minimum_verdict_change=result['minimum_verdict_change'],
                minimum_conclusion_change=result['minimum_conclusion_change'],coverage=result['coverage'])


def assessment(k,p):
    _,result=hypothesis.evaluate(k,p['question'],p['withdrawals'])
    return summarize(result)


def signature(catalog,ids):
    # Direct acquired claim statuses only: no inferred substitute is silently
    # counted as corroboration of a premise that disappeared in a world.
    return [[i,catalog[i]['status'] if i in catalog else 'absent'] for i in ids]


def analysis(k,p):
    """Pure contrast calculation from actual acquired evidence only.

    Let A/B count parent-verdict changed/unchanged worlds. For a probe whose
    direct status changes in a of A and b of B, contrast = a*B-b*A. A positive
    integer expresses association under enumerated exclusions, not causation
    or calibrated probability. The unchanged zero-withdrawal world is a control.
    """
    _,result=hypothesis.evaluate(k,p['question'],p['withdrawals']);before=summarize(result)
    if result['classification']!='sensitive':return before,[]
    evidence=hypothesis.relevant(k,inquiry.spec_for(p['question']))
    claims=knowledge.catalog(dict(k,evidence=evidence))
    grouped={}
    for cid,row in sorted(claims.items()):
        question=inquiry.render_claim(row['claim']);spec=inquiry.spec_for(question)
        if spec is None:continue
        c=row['claim'];rel=c['relation']
        expected=dict(subject=c['subject'],relation=rel if rel in ('is_a','definition') or rel.startswith('attribute:') else None,
                      object=c['object'] if rel=='is_a' else None,scope=c['scope'])
        if spec!=expected:continue
        key=canonical(spec)
        if key not in grouped:grouped[key]=dict(question=question,spec=spec,claim_ids=[],groups=set())
        probe=grouped[key];probe['claim_ids'].append(cid);probe['groups'].update(e['group'] for e in row['evidence'])
    world_rows=[]
    baseline=result['outcomes'][result['baseline']]['assessment']
    base_claims=[x['claim'] for x in baseline['conclusions']]
    for w in result['worlds']:
        removed=set(w['withdrawn'])
        catalog=knowledge.catalog(dict(k,evidence=[e for e in evidence if e['group'] not in removed]))
        other=result['outcomes'][w['outcome']]['assessment']
        world_rows.append((catalog,w['outcome']!=result['baseline'],[x['claim'] for x in other['conclusions']]!=base_claims))
    A=sum(v for _,v,_ in world_rows);B=len(world_rows)-A
    C=sum(c for _,_,c in world_rows);D=len(world_rows)-C
    probes=[]
    for item in grouped.values():
        ids=sorted(item['claim_ids']);base=signature(claims,ids)
        a=b=c=d=0
        for catalog,changed,conclusion_changed in world_rows:
            if signature(catalog,ids)!=base:
                a+=int(changed);b+=int(not changed);c+=int(conclusion_changed);d+=int(not conclusion_changed)
        contrast=a*B-b*A
        if contrast<=0:continue
        probes.append(dict(question=item['question'],spec=item['spec'],claim_ids=ids,groups=sorted(item['groups']),
                           direct_status=base,assessment=inquiry.info(k,item['question']),
                           contrast=contrast,conclusion_contrast=c*D-d*C,
                           changed_parent_worlds=A,unchanged_parent_worlds=B,
                           probe_changes_in_changed=a,probe_changes_in_unchanged=b,
                           conclusion_changed_worlds=C,conclusion_unchanged_worlds=D,
                           probe_changes_in_conclusion_changed=c,probe_changes_in_conclusion_unchanged=d))
    probes.sort(key=lambda x:(-x['contrast'],-x['conclusion_contrast'],canonical(x['spec'])))
    return before,probes


def matches(spec,tokens):
    # Exact subject/object plus relation lexical marker for taxonomy. The
    # attribute key or definition marker is required; generic Lookup retains
    # the original subject/scope rule. No unread assertion is parsed here.
    relevance=inquiry.match(spec,tokens)
    if relevance is None:return False
    if spec['relation']=='is_a':return relevance==3 and '@taxonomy' in tokens
    if spec['relation']=='definition':return relevance==3
    return True


def rank(probe,source,group,sc,gc):
    return [probe['contrast'],probe['conclusion_contrast'],int(group not in probe['groups']),
            -gc[group],-sc[source]]


def count(state):return sum('challenge' in t for t in state['trace'])


def forecast(state,host,name):
    from .unified import MAX_ACTIONS,knowledge_done
    require(state['identity']==host.identity(),'challenge host identity mismatch')
    p=parent(state,name);k=state['knowledge'];used=count(state)
    remaining=max(0,min(MAX_CHALLENGE_ACTIONS-used,MAX_ACTIONS-state['actions']))
    before,probes=analysis(k,p) if remaining else (assessment(k,p),[])
    corpus=host.corpus;index=inquiry.lexical_index(corpus);selected=None;best=None;available=0;matched=set();pairs=0
    if remaining and probes and not knowledge_done(state):
        sc,gc=inquiry.exposures(k,corpus);seen=set(k['seen'])
        candidates=[v for v in corpus.passages.values() if v.key not in seen and v.source not in k['revoked']]
        available=len(candidates)
        for i,probe in enumerate(probes):
            for passage in candidates:
                if not matches(probe['spec'],index[passage.key]):continue
                matched.add(passage.key);pairs+=1;score=rank(probe,passage.source,passage.group,sc,gc)
                order=tuple(-v for v in score)+(i,passage.key)
                if best is None or order<best:
                    best=order;selected=dict(probe=probe,passage=passage.key,source=passage.source,group=passage.group,rank=score)
    reason=('lifetime_budget' if state['actions']>=MAX_ACTIONS else 'challenge_budget' if used>=MAX_CHALLENGE_ACTIONS else
            'knowledge_complete' if knowledge_done(state) else
            'capacity_exceeded' if before['status']=='withheld' else
            'no_relevant_evidence' if before['classification']=='no_relevant_evidence' else
            'invariant_within_bound' if before['classification']=='invariant_within_bound' else
            'no_discriminating_probe' if not probes else 'no_matching_passage' if selected is None else 'dispatch')
    return dict(format=FORMAT,action=state['actions'],parent=p,before=before,probes=probes,
                index_anchor=inquiry.index_anchor(corpus,index),used=used,remaining_actions=remaining,
                considered_passages=available,candidate_passages=len(matched),candidate_pairs=pairs,
                selected=selected,reason=reason)


def project(state,host,name):
    plan=forecast(state,host,name)
    return dict(plan,checkpoint_anchor=fingerprint(state),authorization='inspection_only',plan_anchor=fingerprint(plan))


def reason_for(plan):
    return dict(kind='evidence-challenge',hypothesis=plan['parent']['id'],hypothesis_receipt=plan['parent']['receipt'],
                question=plan['selected']['probe']['question'],plan_anchor=fingerprint(plan))


def effect(before,after):
    if before['slice_anchor']==after['slice_anchor']:return 'no_relevant_change'
    if after['status']=='withheld':return 'simulation_withheld'
    if before['baseline']!=after['baseline']:return 'actual_verdict_changed'
    if before['classification']!=after['classification']:return 'sensitivity_class_changed'
    if (before['minimum_verdict_change'],before['minimum_conclusion_change'])!=(after['minimum_verdict_change'],after['minimum_conclusion_change']):
        return 'minimum_withdrawal_change'
    return 'relevant_evidence_added'


def receipt(plan,k):
    after=assessment(k,plan['parent']);before=plan['before'];probe=plan['selected']['probe']
    observed=inquiry.info(k,probe['question'])
    return dict(format=FORMAT,parent=plan['parent'],plan_anchor=fingerprint(plan),index_anchor=plan['index_anchor'],
                selected=plan['selected'],before=before,after=after,effect=effect(before,after),
                probe_after=observed,probe_transition=inquiry.transition(probe['assessment'],observed))


def verify(state):
    """Replay the historical contrast and actual post-acquisition simulation."""
    events=[t for t in state['trace'] if 'challenge' in t]
    require(len(events)<=MAX_CHALLENGE_ACTIONS,'challenge action capacity')
    for t in events:
        a=t['action'];r=t['challenge'];sel=r['selected'];probe=sel['probe']
        require(set(r)=={'format','parent','plan_anchor','index_anchor','selected','before','after','effect','probe_after','probe_transition'} and
                r['format']==FORMAT and inquiry._digest(r['plan_anchor']) and inquiry._digest(r['index_anchor']) and
                set(sel)=={'probe','passage','source','group','rank'} and t['lane']=='knowledge' and
                t['scheduling']['eligible']==['knowledge'],'challenge receipt format')
        p=parent(state,r['parent']['id'],a-1);require(p==r['parent'],'challenge parent binding')
        before=inquiry.snapshot_after(state,a-1);after=inquiry.snapshot_after(state,a)
        require(fingerprint(before)==t['before'] and fingerprint(after)==t['after'] and
                len(after['seen'])==len(before['seen'])+1 and after['seen'][-1]==sel['passage']==t['detail']['passage'],
                'challenge acquired passage')
        b,probes=analysis(before,p);require(b==r['before'] and probe in probes,'challenge historical probe')
        src=before['sources'].get(sel['source'])
        require(src is not None and sel['passage'].startswith(sel['source']+':') and
                sel['group']==src['group'] and sel['source'] not in before['revoked'],'challenge source authorization')
        sc=Counter(x.split(':',1)[0] for x in before['seen']);gc=Counter(before['sources'][x.split(':',1)[0]]['group'] for x in before['seen'])
        require(sel['rank']==rank(probe,sel['source'],sel['group'],sc,gc),'challenge rank bookkeeping')
        k_event=after['trace'][-1]
        require(k_event['reason']==dict(kind='evidence-challenge',hypothesis=p['id'],hypothesis_receipt=p['receipt'],
                question=probe['question'],plan_anchor=r['plan_anchor']) and k_event['outcome']==t['detail']['outcome'],
                'challenge acquisition continuity')
        new=assessment(after,p);observed=inquiry.info(after,probe['question'])
        require(new==r['after'] and effect(b,new)==r['effect'] and observed==r['probe_after'] and
                inquiry.transition(probe['assessment'],observed)==r['probe_transition'],'challenge result replay')
    n=sum(t['lane']=='knowledge' for t in state['trace']);suffix=state['knowledge']['trace'][-n:] if n else []
    tagged=[e for e in suffix if e.get('reason',{}).get('kind')=='evidence-challenge']
    require([e['passage'] for e in tagged]==[t['detail']['passage'] for t in events],'challenge acquisition inventory')
    return True


def audit(state,host):
    """Host-bound replay verifies lexical ranking and re-extraction."""
    from copy import deepcopy
    require(state['identity']==host.identity(),'challenge audit host mismatch');records=[]
    for t in state['trace']:
        if 'challenge' not in t:continue
        i=t['action']-1;before=inquiry.snapshot_after(state,i);r=t['challenge']
        historical=dict(state,knowledge=before,actions=i,trace=state['trace'][:i]);p=forecast(historical,host,r['parent']['id'])
        require(p['reason']=='dispatch' and fingerprint(p)==r['plan_anchor'] and p['selected']==r['selected'] and
                p['index_anchor']==r['index_anchor'],'challenge host ranking replay')
        k=deepcopy(before);passage=host.corpus.passages[p['selected']['passage']]
        require(knowledge.step(k,host.corpus,selection=(passage,reason_for(p))) and fingerprint(k)==t['after'] and receipt(p,k)==r,
                'challenge host acquisition replay')
        records.append(dict(action=t['action'],passage=passage.key,plan_anchor=r['plan_anchor']))
    return dict(format=FORMAT,checkpoint_anchor=fingerprint(state),verified_actions=len(records),records=records,
                index_anchor=inquiry.index_anchor(host.corpus))


def history(state):
    rows=[dict(action=t['action'],**t['challenge']) for t in state['trace'] if 'challenge' in t]
    return dict(format=FORMAT,checkpoint_anchor=fingerprint(state),actions=len(rows),remaining=MAX_CHALLENGE_ACTIONS-len(rows),history=rows)


def describe(view):
    if not view['history']:return 'No committed hypothesis-guided challenges. An explicit foreground run is required.'
    last=view['history'][-1]
    return (f"{view['actions']} committed challenges; {view['remaining']} actions available. Latest tested premise: "
            f"{last['selected']['probe']['question']}. Result: {last['effect'].replace('_',' ')}. "
            'The original hypothesis remains unchanged; sensitivity is conditional evidence analysis, not truth.')
