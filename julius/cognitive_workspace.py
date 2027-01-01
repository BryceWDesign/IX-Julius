"""Versioned, bounded shared cognitive read model and executive control frame.

The committed unified checkpoint is authoritative. This module projects its state;
it never creates observations, promotes hypotheses, or authorizes execution.
The scheduling frame is consumed by the existing executive policy, not a
second scheduler. No secondary database or checkpoint migration is required.
"""
from dataclasses import dataclass
from .core import canonical, fingerprint, require

LANES = ('knowledge', 'expansion', 'research', 'mission')
POLICIES = ('adaptive', 'fixed')
FAIR_AGE = 6
FORMAT = 'julius-cognitive-workspace-v1'
MAX_RECENT = 16


@dataclass(frozen=True, slots=True)
class ControlFrame:
    """Immutable scheduler input. Counts are in LANES order, not probabilities."""

    policy: str
    eligible: tuple
    demand: tuple
    age: tuple
    reward: tuple
    cursor: int

    def __post_init__(self):
        require(self.policy in POLICIES and type(self.eligible) is tuple
                and self.eligible == tuple(l for l in LANES if l in self.eligible),
                'invalid executive lanes')
        for values in (self.demand, self.age, self.reward):
            require(type(values) is tuple and len(values) == len(LANES)
                    and all(type(v) is int and v >= 0 for v in values),
                    'invalid executive counters')
        require(type(self.cursor) is int and 0 <= self.cursor < len(LANES),
                'invalid executive cursor')

    @classmethod
    def from_state(cls, state, eligible, demand):
        return cls(state['policy'], tuple(eligible),
                   tuple(demand.get(l, 0) for l in LANES),
                   tuple(state['age'][l] for l in LANES),
                   tuple(state['reward'][l] for l in LANES),
                   state['cursor'])

    def decision(self):
        """Preserve the original policy and its exact scheduling receipts."""
        if not self.eligible:
            return None, {}
        lanes = list(self.eligible)
        if self.policy == 'fixed':
            order = LANES[self.cursor:] + LANES[:self.cursor]
            return next(l for l in order if l in lanes), dict(policy='fixed', eligible=lanes)
        age = dict(zip(LANES, self.age, strict=True))
        reward = dict(zip(LANES, self.reward, strict=True))
        demand = {l: v for l, v in zip(LANES, self.demand, strict=True) if v}
        scores = {l: 4 * min(8, demand.get(l, 0)) + reward[l] + age[l] for l in lanes}
        aged = [l for l in lanes if age[l] >= FAIR_AGE]
        choice = (max(aged, key=lambda l: (age[l], -LANES.index(l))) if aged
                  else max(lanes, key=lambda l: (scores[l], -LANES.index(l))))
        return choice, dict(policy='adaptive', eligible=lanes, demand=demand,
                            scores=scores, aged=aged, fairness_override=bool(aged))

    def advance(self, lane, progress):
        """Compute the next executive counters from actual committed progress."""
        require(lane is not None and lane == self.decision()[0]
                and type(progress) is int and progress >= 0, 'invalid executive progress')
        age = dict(zip(LANES, self.age, strict=True))
        reward = dict(zip(LANES, self.reward, strict=True))
        reward[lane] = (3 * reward[lane] + min(4, progress) * 4) // 4
        for item in LANES:
            age[item] = age[item] + 1 if item in self.eligible and item != lane else 0
        return dict(age=age, reward=reward, cursor=(LANES.index(lane) + 1) % len(LANES))

    def view(self):
        selected, reason = self.decision()
        return dict(policy=self.policy, eligible=list(self.eligible),
                    demand=dict(zip(LANES, self.demand, strict=True)),
                    age=dict(zip(LANES, self.age, strict=True)),
                    reward=dict(zip(LANES, self.reward, strict=True)),
                    cursor=self.cursor, selected=selected, scheduling=reason)


def verify_control(state):
    """Recompute executive state from the existing committed scheduler receipts.

    Recorded eligible sets and demand are historical inputs, not reconstructed
    world observations. We verify policy arithmetic, order, and counter continuity;
    this is not authentication against a writer able to rewrite the whole ledger.
    """
    policy = state['policy']
    counters = dict(policy=policy, age=dict.fromkeys(LANES, 0),
                    reward=dict.fromkeys(LANES, 0), cursor=0)
    for event in state['trace']:
        why = event['scheduling']
        require(type(why) is dict and type(why.get('eligible')) is list
                and why.get('policy') == policy, 'executive receipt format')
        demand = why.get('demand', {})
        require(type(demand) is dict and set(demand) <= set(LANES)
                and all(type(v) is int and v > 0 for v in demand.values()),
                'executive receipt demand')
        frame = ControlFrame.from_state(counters, why['eligible'], demand)
        lane, expected = frame.decision()
        require(sum(k in event for k in ('regulation','planning','inquiry','challenge','investigation'))<=1,'exclusive executive receipts')
        if 'regulation' in event:expected['admission']='regulated'
        if 'planning' in event:expected['admission']='planned'
        if 'inquiry' in event:expected['admission']='inquiry'
        if 'challenge' in event:expected['admission']='challenge'
        if 'investigation' in event:expected['admission']='investigation'
        require(lane == event['lane'] and canonical(expected) == canonical(why),
                'executive receipt decision')
        counters.update(frame.advance(lane, event['progress']))
    require(all(canonical(state[k]) == canonical(counters[k]) for k in ('age', 'reward', 'cursor')),
            'executive counter continuity')
    return True


def _mission_refs(state, ready):
    """Metadata only; no question, target, answer, or arbitrary source text copied."""
    entries = []
    for m in sorted(state['missions'].values(), key=lambda item: item['sequence']):
        q = m['request']
        item = dict(id=q['id'], kind=q['kind'], sequence=m['sequence'],
                    submitted_at=m['submitted_at'], status=m['status'],
                    ready=m['status'] == 'pending' and ready(state, m),
                    request_anchor=fingerprint(q))
        if q['kind']=='review':
            item['review_source']=q['source']
        if m['status'] == 'complete':
            item.update(completed_at=m['completed_at'], source_anchor=m['source_anchor'],
                        result_status=m['result']['status'], receipt=m['receipt'])
        entries.append(item)
    return entries


def project(state):
    """Build a JSON-safe detached view from one validated unified snapshot.

    Callers reading persisted state must use unified_store.read_state (or load)
    first. Anchors and receipt references bind the view to that exact state.
    A selected lane is a proposed next action, never proof it has executed.
    """
    from . import unified
    from collections import Counter

    frame = unified.control_frame(state)
    executive = frame.view()
    missions = _mission_refs(state, unified.ready)
    k, e, r = state['knowledge'], state['expansion'], state['research']
    subjects = list(r['sources'].values()) if r is not None else []
    # Only accepted discoveries count; simulated and externally audited
    # discoveries are deliberately separated. Neither is generalized truth.
    approved = [x for x in subjects if x['discovery'] is not None]
    recent = [
        dict(action=t['action'], lane=t['lane'], before=t['before'], after=t['after'],
             event_anchor=fingerprint(t), progress=t['progress'])
        for t in state['trace'][-MAX_RECENT:]
    ]
    status = ('lifetime_budget' if state['actions'] >= unified.MAX_ACTIONS
              else 'ready' if frame.eligible else 'resting')
    next_lane = executive['selected'] if status == 'ready' else None
    next_mission = (next((m['id'] for m in missions if m['ready']), None)
                    if next_lane == 'mission' else None)
    data = dict(
        format=FORMAT, checkpoint_anchor=fingerprint(state), action=state['actions'],
        lifecycle=status, authorization='foreground_only',
        budget=dict(actions_remaining=unified.MAX_ACTIONS - state['actions'],
                    research_limit=state['research_limit'],
                    research_steps=r['step'] if r is not None else 0,
                    missions_remaining=unified.MAX_MISSIONS - len(missions)),
        focus=dict(next_lane=next_lane, next_mission=next_mission,
                   last_lane=recent[-1]['lane'] if recent else None),
        executive=executive,
        components=dict(
            knowledge=dict(anchor=fingerprint(k), source_identity=state['identity']['knowledge'],
                           seen=len(k['seen']), total=state['knowledge_total'],
                           evidence_records=len(k['evidence']), revoked=len(k['revoked'])),
            expansion=dict(anchor=fingerprint(e), source_identity=state['identity']['expansion'],
                           round=e['round'], total_rounds=len(e['round_hashes']),
                           library_anchor=fingerprint(e['library']),
                           retained_capabilities=len(e['library'])),
            research=dict(anchor=fingerprint(r), source_identity=state['identity']['research'],
                          status=r['status'] if r is not None else 'not_started',
                          subjects=len(subjects),
                          external_discoveries=sum(x['origin'] is None for x in approved),
                          model_relative_discoveries=sum(x['origin'] is not None for x in approved),
                          capability_anchor=r.get('capability_anchor') if r is not None else None),
            mission=dict(anchor=fingerprint(state['missions']),
                         pending=sum(m['status'] == 'pending' for m in missions),
                         ready=sum(m['ready'] for m in missions),
                         completed=sum(m['status'] == 'complete' for m in missions),
                         result_statuses=dict(Counter(m['result_status'] for m in missions
                                                      if m['status'] == 'complete')))),
        missions=missions, recent_events=recent,
        compute=dict(state['compute']),
    )
    if 'association_memory' in state or any(m['kind']=='association' for m in missions):
        from .association import view
        data['components']['association']=view(state)
    if any('inquiry' in t for t in state['trace']):
        from .targeted_inquiry import history
        inquiries=history(state)
        data['inquiry']=dict(actions=inquiries['actions'],remaining=inquiries['remaining'],
                              last=inquiries['history'][-1])
    if any(m['kind']=='hypothesis' for m in missions):
        from .hypothesis import history
        data['hypotheses']=history(state)
    if any('challenge' in t for t in state['trace']):
        from .evidence_challenge import history
        challenges=history(state)
        data['challenge']=dict(actions=challenges['actions'],remaining=challenges['remaining'],last=challenges['history'][-1])
    if any('investigation' in t for t in state['trace']):
        from .adaptive_inquiry import history
        v=history(state)
        data['investigation']=dict(actions=v['actions'],remaining=v['remaining'],routes=v['routes'],last=v['history'][-1])
    if any(m['kind']=='population' for m in missions):
        from .population_mission import history
        data['population']=history(state)
    if any(m['kind']=='lifelong' for m in missions):
        from .lifelong import history
        data['lifelong']=history(state)
    data['workspace_anchor'] = fingerprint(data)
    return data


def validate(state, view):
    """Reject stale, tampered or mismatched views, even if rehashed by a caller."""
    require(type(view) is dict and canonical(view) == canonical(project(state)),
            'workspace does not match checkpoint')
    return True


def describe(view):
    """Compact truthful status from the same structured projection (no inference)."""
    c = view['components']
    focus = view['focus']
    next_action = focus['next_lane'] or 'none'
    if focus['next_mission'] is not None:
        next_action += ' (' + focus['next_mission'] + ')'
    associative = c.get('association')
    association_text = (f"Active associative links: {associative['active_links']}/{associative['capacity']}. "
                        if associative is not None else '')
    return (
        f"Committed actions: {view['action']}. State: {view['lifecycle']}. "
        f"Next eligible executive choice: {next_action}. "
        f"Knowledge passages: {c['knowledge']['seen']}/{c['knowledge']['total']}. "
        f"Retained validated capabilities: {c['expansion']['retained_capabilities']}. "
        f"Research steps: {view['budget']['research_steps']}/{view['budget']['research_limit']}. "
        f"Audited external hypotheses: {c['research']['external_discoveries']}; "
        f"model-relative simulation hypotheses: {c['research']['model_relative_discoveries']}. "
        f"Missions ready: {c['mission']['ready']}; pending: {c['mission']['pending']}; "
        f"completed: {c['mission']['completed']}. "
        f"Remaining action allowance: {view['budget']['actions_remaining']}. "
        + association_text +
        "This is a read-only committed workspace. Execution requires an explicit foreground run."
    )
