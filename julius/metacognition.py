"""Bounded native re-evaluation of committed semantic decisions.

Review compares two evidence-bound outputs, never infers factual truth from
agreement, and never creates missions or changes earlier receipts.
"""
import json
from hashlib import sha256
from .core import canonical, fingerprint, require, ContractError

FORMAT = 'julius-semantic-review-v1'
MAX_REVIEWS = 16
UNRESOLVED = frozenset(('unknown', 'withheld', 'unavailable', 'ambiguous',
                        'disputed', 'mixed_sources'))
ACQUIRED = frozenset(('provisional', 'corroborated', 'inferred'))


def semantic_anchor(knowledge_anchor):
    from .universal_semantics import WORLD
    from .semantic_reasoning import SEED
    return fingerprint([knowledge_anchor, sha256(WORLD.read_bytes()).hexdigest(),
                        sha256(SEED.read_bytes()).hexdigest()])


def resolve_semantic(knowledge_state, question):
    """The same local resolution path for first answers and later reviews."""
    from . import knowledge
    from .universal_semantics import Universal
    from .semantic_reasoning import Reasoner
    from .conversation import initial, respond
    from .understanding_dialogue import respond as understand
    from .dialogue import converse

    def native(q, state):
        learned = knowledge.query(knowledge_state, q)
        if learned.get('status') not in ('unknown', 'withheld', 'unavailable'):
            return dict(kind='Acquired knowledge', **learned)
        return understand(state, q) or converse(state, q, 1, respond)

    result = Universal(Reasoner()).standalone(question, initial(), native)
    result.setdefault('status', 'recorded' if result.get('kind') not in
                      ('Unknown', 'Clarification', 'Guide') else 'unknown')
    return semantic_anchor(fingerprint(knowledge_state)), json.loads(canonical(result))


def snapshot_at(state, action):
    """Recover the actual committed knowledge anchor before one mission action."""
    anchor = state['base_anchors']['knowledge']
    for event in state['trace'][:action-1]:
        if event['lane'] == 'knowledge':
            anchor = event['after']
    return anchor


def historical_knowledge(state, action):
    """Reverse only unified append-only acquisitions; imported state stays intact."""
    k = state['knowledge']
    later = [t['detail']['passage'] for t in state['trace'][action:]
             if t['lane']=='knowledge']
    n = len(later)
    if not n:
        previous = k
    else:
        require(k['seen'][-n:]==later and
                [t.get('passage') for t in k['trace'][-n:]]==later,
                'review knowledge history suffix')
        removed=set(later)
        previous=dict(k,seen=k['seen'][:-n],trace=k['trace'][:-n],
                      evidence=[e for e in k['evidence'] if e['passage'] not in removed],
                      revision=k['revision']-n)
    require(fingerprint(previous)==snapshot_at(state,action),'review historical knowledge anchor')
    return previous


def direct_drift(previous, current, question):
    """Check the actual question against both local evidence catalogs.

    This is a triage signal, not an assumption that the semantic answer used
    the catalog. The full semantic pipeline is always rerun on review.
    """
    from .knowledge import query
    try:
        a,b=query(previous,question),query(current,question)
    except ContractError:
        return dict(available=False,changed=False,previous_status=None,current_status=None)
    return dict(available=True,changed=canonical(a)!=canonical(b),
                previous_status=a['status'],current_status=b['status'])


def assessed_status(result):
    """Keep raw receipts; recognize the legacy inference abstention template."""
    status=result['status']
    if (status=='recorded' and result.get('kind')=='Inference' and
            result.get('text','').startswith('I don’t know whether ')):
        return 'unknown'
    return status


def verdict(result):
    return {key: result.get(key) for key in ('kind', 'status', 'text')}


def claims(result):
    if result.get('kind') != 'Acquired knowledge':
        return set()
    return {row['id'] for row in result['entries']}


def compare(previous, current):
    """Compare output and acquired claim IDs, not hidden ground truth."""
    a, b = verdict(previous), verdict(current)
    before, after = claims(previous), claims(current)
    changed = a != b
    before_status,after_status=assessed_status(previous),assessed_status(current)
    if current.get('kind') == 'Acquired knowledge' and b['status'] == 'disputed' and before_status != 'disputed':
        outcome = 'conflict_detected'
    elif before_status not in UNRESOLVED and after_status in UNRESOLVED:
        outcome = 'became_unresolved'
    elif before_status in UNRESOLVED and current.get('kind') == 'Acquired knowledge' and after_status in ACQUIRED:
        outcome = 'new_acquired_answer'
    elif previous.get('kind') == current.get('kind') == 'Acquired knowledge' and before == after and a['status'] != b['status']:
        outcome = 'support_status_changed'
    elif changed:
        outcome = 'output_changed'
    elif canonical(previous) != canonical(current):
        outcome = 'support_detail_changed'
    else:
        outcome = 'unchanged'
    return dict(outcome=outcome, verdict_changed=changed,
                previous_assessment_status=before_status,current_assessment_status=after_status,
                added_claims=sorted(after-before), removed_claims=sorted(before-after),
                retained_claims=sorted(before & after))


def evaluate(state, source):
    """An authorized review uses the completed corpus and the original question."""
    from .unified import knowledge_done
    prior = state['missions'][source]
    require(prior['request']['kind'] == 'semantic' and prior['status']=='complete'
            and knowledge_done(state), 'review prerequisites')
    previous_knowledge = historical_knowledge(state, prior['completed_at'])
    old_k = fingerprint(previous_knowledge)
    new_k = fingerprint(state['knowledge'])
    current_anchor, current = resolve_semantic(state['knowledge'], prior['request']['question'])
    previous = prior['result']
    result = dict(format=FORMAT, status='recorded', source=source,
                  previous_receipt=prior['receipt'], previous_result_anchor=fingerprint(previous),
                  previous_source_anchor=prior['source_anchor'],
                  previous_knowledge_anchor=old_k, current_knowledge_anchor=new_k,
                  previous_source_binding_matches=prior['source_anchor']==semantic_anchor(old_k),
                  current_source_anchor=current_anchor,
                  direct_evidence=direct_drift(previous_knowledge,state['knowledge'],prior['request']['question']),
                  previous_status=previous['status'], previous_kind=previous.get('kind'),
                  current=current, **compare(previous,current))
    return fingerprint([prior['receipt'],current_anchor]), result


def verify(state):
    """Check chronology, dependency closure, then replay completed review results."""
    from .unified import knowledge_done
    reviews = [m for m in state['missions'].values() if m['request']['kind']=='review']
    require(len(reviews)<=MAX_REVIEWS, 'review capacity')
    sources = set()
    for m in reviews:
        request = m['request']
        source = request.get('source')
        require(set(request)=={'id','kind','source'} and type(source) is str
                and source in state['missions'] and source not in sources, 'review source inventory')
        sources.add(source)
        prior = state['missions'][source]
        require(prior['request']['kind']=='semantic' and prior['sequence']<m['sequence']
                and prior['submitted_at']<=m['submitted_at'], 'review source chronology')
        if m['status']=='pending':
            continue
        require(prior['status']=='complete' and prior['completed_at']<m['completed_at']
                and knowledge_done(state)
                and not any(t['lane']=='knowledge' for t in state['trace'][m['completed_at']:]),
                'review completion dependencies')
        anchor, expected = evaluate(state, source)
        require(anchor==m['source_anchor'] and canonical(expected)==canonical(m['result']),
                'review replay mismatch')
    return True


def project(state):
    """Read-only effective assessment; existing mission results stay immutable."""
    from .unified import knowledge_done, MAX_MISSIONS
    current_k = fingerprint(state['knowledge'])
    current_anchor = semantic_anchor(current_k)
    reviews = {m['request']['source']:m for m in state['missions'].values()
               if m['request']['kind']=='review'}
    slots = min(MAX_REVIEWS-len(reviews),MAX_MISSIONS-len(state['missions']))
    rows = []
    for m in sorted(state['missions'].values(),key=lambda x:x['sequence']):
        if m['request']['kind']!='semantic' or m['status']!='complete':
            continue
        name = m['request']['id']
        review = reviews.get(name)
        old_knowledge=historical_knowledge(state,m['completed_at'])
        old_k=fingerprint(old_knowledge)
        drift=direct_drift(old_knowledge,state['knowledge'],m['request']['question'])
        stale = m['source_anchor']!=current_anchor
        old_binding=m['source_anchor']==semantic_anchor(old_k)
        candidate=stale and (drift['changed'] or not old_binding)
        row = dict(id=name,question=m['request']['question'],original_receipt=m['receipt'],
                   original_status=m['result']['status'],knowledge_changed=old_k!=current_k,
                   original_source_binding_matches=old_binding,direct_evidence=drift,
                   original_snapshot_current=not stale,review_id=None,review_status=None,
                   outcome=None,effective=m['result'],effective_receipt=m['receipt'],
                   effective_snapshot_current=not stale,
                   recommendation=('review_candidate' if candidate and slots>0 else
                                   'review_capacity' if candidate else
                                   'snapshot_changed_no_direct_drift' if stale else 'no_snapshot_change'))
        if review is not None:
            row.update(review_id=review['request']['id'],review_status=review['status'],
                       recommendation='review_pending')
            if review['status']=='complete':
                r=review['result']
                row.update(outcome=r['outcome'],effective=r['current'],
                           effective_receipt=review['receipt'],effective_assessment_status=r['current_assessment_status'],
                           effective_snapshot_current=r['current_source_anchor']==current_anchor,
                           recommendation='review_complete')
        rows.append(row)
    view=dict(format=FORMAT,checkpoint_anchor=fingerprint(state),
              knowledge_complete=knowledge_done(state),remaining_passages=state['knowledge_total']-len(state['knowledge']['seen']),
              remaining_review_slots=slots,rows=rows)
    return dict(view,reflection_anchor=fingerprint(view))


def recommendations(state, limit=4):
    """Draft a finite, deterministic review portfolio from direct evidence drift."""
    require(type(limit) is int and 1<=limit<=MAX_REVIEWS,'review admission limit')
    view=project(state)
    candidates=[r for r in view['rows'] if r['recommendation']=='review_candidate']
    # Select a newly detected dispute ahead of ordinary evidence updates.
    # The ordering makes no prediction about correctness.
    candidates.sort(key=lambda r: (r['direct_evidence']['current_status']!='disputed',
                                   not (r['direct_evidence']['previous_status']=='unknown' and
                                        r['direct_evidence']['current_status'] in ACQUIRED)))
    ids=set(state['missions'])
    requests=[]
    for row in candidates[:min(limit,view['remaining_review_slots'])]:
        token=fingerprint([FORMAT,row['original_receipt']])[:40]
        name='review-'+token
        suffix=0
        while name in ids:
            suffix+=1
            name='review-'+token+'-'+str(suffix)
        ids.add(name)
        requests.append(dict(id=name,kind='review',source=row['id']))
    return requests


def describe(view):
    rows=view['rows']
    pending=sum(r['review_status']=='pending' for r in rows)
    completed=sum(r['review_status']=='complete' for r in rows)
    candidates=sum(r['recommendation']=='review_candidate' for r in rows)
    details='; '.join(f"{r['id']}: {r['effective_assessment_status']}" +
                      (f" ({r['outcome']})" if r['outcome'] else "") +
                      ("" if r['effective_snapshot_current'] else " (older snapshot)")
                      for r in rows[:12])
    return (f"Semantic decisions: {len(rows)}. Completed reviews: {completed}. "
            f"Pending reviews: {pending}. Review candidates: {candidates}. "
            f"Remaining authorized passages: {view['remaining_passages']}. "
            + (details+'. ' if details else '') +
            "Read-only evidence assessment; review is not a verified truth judgment.")
