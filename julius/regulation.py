"""Bounded prospective mission regulation over the committed cognitive workspace.

Action bounds describe dispatches to resolution (including abstention), not answer
correctness, probability, elapsed time, emotion, or a drive to stay operational.
Only an explicitly authorized foreground regulated run consumes this plan.
"""
from .core import canonical, fingerprint, require

FORMAT = 'julius-regulation-v1'
DEFAULT_STEPS = 32


def _bounds(request, knowledge_left, expansion_left, research_left,
            research_ready, source_pending):
    """(next lane, minimum actions, maximum actions) for one dependency chain."""
    kind = request['kind']
    if kind in ('knowledge', 'association') and knowledge_left:
        return 'knowledge', knowledge_left + 1, knowledge_left + 1
    if kind == 'review':
        cost=knowledge_left+1+int(source_pending)
        return ('mission' if source_pending or not knowledge_left else 'knowledge',cost,cost)
    if kind in ('synthesis', 'understanding') and expansion_left:
        return 'expansion', expansion_left + 1, expansion_left + 1
    if kind == 'understanding_transfer' and source_pending:
        return ('expansion' if expansion_left else 'mission',
                expansion_left + 2, expansion_left + 2)
    if kind == 'research' and not research_ready:
        # ASC may retire, audit, generate topics or rest before the limit.
        # At least one research dispatch is needed; at most research_left,
        # including a possible final no-observation dispatch to resting.
        require(research_left > 0, 'regulation research bound')
        return ('expansion' if expansion_left else 'research',
                expansion_left + 2, expansion_left + research_left + 1)
    return 'mission', 1, 1


def _plan(action, steps, knowledge_left, expansion_left, research_left,
          pending, research_ready):
    """Pure policy, shared by prospective inspection, dispatch and replay."""
    from .unified import MAX_ACTIONS
    require(type(steps) is int and 0 <= steps <= MAX_ACTIONS
            and type(action) is int and 0 <= action <= MAX_ACTIONS,
            'regulation action budget')
    require(all(type(n) is int and n >= 0
                for n in (knowledge_left, expansion_left, research_left)),
            'regulation dependency counts')
    effective = min(steps, MAX_ACTIONS - action)
    ids = {m['request']['id'] for m in pending}
    options = []
    for m in pending:
        request = m['request']
        lane, lower, upper = _bounds(
            request, knowledge_left, expansion_left, research_left,
            request['kind'] == 'research' and research_ready(request['source']),
            request.get('source') in ids,
        )
        status = ('blocked' if lower > effective else
                  'within_bound' if upper <= effective else 'uncertain_fit')
        options.append(dict(id=request['id'], kind=request['kind'], sequence=m['sequence'],
                            next_lane=lane, minimum_actions=lower, maximum_actions=upper,
                            status=status))
    choices = [o for o in options if o['status'] != 'blocked']
    # Prefer a bounded route, then smaller worst-case and best-case cost.
    # All ready missions cost exactly one dispatch, so sequence order agrees
    # with the existing mission dispatcher, including transfer prerequisites.
    best = min(choices, key=lambda o: (o['status'] != 'within_bound',
                                      o['maximum_actions'], o['minimum_actions'],
                                      o['sequence']), default=None)
    reason = ('lifetime_budget' if action == MAX_ACTIONS else
              'missions_complete' if not options else
              'action_budget' if steps == 0 else
              'regulation_budget' if best is None else 'dispatch')
    return dict(format=FORMAT, action=action, requested_steps=steps,
                effective_steps=effective, lifetime_remaining=MAX_ACTIONS-action,
                dependencies=dict(knowledge_actions=knowledge_left,
                                  expansion_actions=expansion_left,
                                  research_allowance=research_left),
                reason=reason, selected=best, options=options)


def forecast(state, steps=DEFAULT_STEPS):
    """Read-only prospective plan for this snapshot and hypothetical allowance."""
    from . import unified
    r = state['research']
    view = _plan(
        state['actions'], steps,
        state['knowledge_total']-len(state['knowledge']['seen']),
        len(state['expansion']['round_hashes'])-state['expansion']['round'],
        state['research_limit']-(r['step'] if r is not None else 0),
        unified.pending(state),
        lambda source: unified.research_done(state) or (
            r is not None and r['sources'][source]['closed']),
    )
    if view['selected'] is not None:
        require(view['selected']['next_lane'] in unified.eligible(state),
                'regulation dependency is not eligible')
    return view


def project(state, steps=DEFAULT_STEPS):
    """Detached, anchored inspection; never authorizes or performs a dispatch."""
    view = forecast(state, steps)
    view['checkpoint_anchor'] = fingerprint(state)
    view['authorization'] = 'inspection_only'
    view['forecast_anchor'] = fingerprint(view)
    return view


def receipt(plan):
    """Compact replay input and commitment to the entire prospective plan."""
    require(plan['reason'] == 'dispatch' and plan['selected'] is not None,
            'regulation requires a selected dispatch')
    return dict(format=FORMAT, requested_steps=plan['requested_steps'],
                selected=plan['selected']['id'], plan_anchor=fingerprint(plan))


def history_inputs(state):
    """Yield pre-dispatch inputs for the two prospective control policies.

    The final state and action receipts supply exact knowledge/expansion counts;
    ASC closure is recovered from its retained trace. Mission submissions and
    completions determine the historical queue. This is internal consistency,
    not a signature against an author able to rewrite the entire checkpoint.
    """
    trace = state['trace']
    missions = sorted(state['missions'].values(), key=lambda m: m['sequence'])
    for m in missions:
        require(type(m['submitted_at']) is int and 0 <= m['submitted_at'] <= state['actions']
                and (m['status'] != 'complete' or m['submitted_at'] < m['completed_at']),
                'regulation mission chronology')
    k_left = state['knowledge_total']-len(state['knowledge']['seen']) + sum(
        t['lane'] == 'knowledge' for t in trace)
    e_left = len(state['expansion']['round_hashes'])-state['expansion']['round'] + sum(
        t['lane'] == 'expansion' for t in trace)
    r = state['research']
    research_events = [t for t in trace if t['lane'] == 'research']
    r_step = (r['step'] if r is not None else 0) - sum(
        t['detail']['subject'] is not None for t in research_events)
    require(r_step >= 0, 'regulation research chronology')
    r_resting = (r is not None and not research_events and r['status'] == 'resting')
    closed_at = {}
    if r is not None:
        for exp in r['trace']:
            if exp['action'] == 'retire_unresolved' or 'review' in exp:
                closed_at[exp['source']] = exp['step']
        # Respect already-imported closure even if it predates the retained
        # unified history; no new closure is inferred from an open subject.
        if 'research' in state['imports']:
            for name, subject in r['sources'].items():
                if subject['closed'] and name not in closed_at:
                    closed_at[name] = r_step
    for t in trace:
        action = t['action']-1
        if 'regulation' in t or 'planning' in t:
            available = [m for m in missions if m['submitted_at'] <= action]
            queue = [m for m in available
                     if m['status'] == 'pending' or m['completed_at'] > action]
            ready_sources = {m['request']['source'] for m in queue
                             if m['request']['kind'] == 'research'
                             and (r_resting or r_step >= state['research_limit']
                                  or (m['request']['source'] in closed_at
                                      and closed_at[m['request']['source']] <= r_step))}
            yield t, k_left, e_left, state['research_limit']-r_step, queue, ready_sources, {
                m['request']['id'] for m in available}
        if t['lane'] == 'knowledge':
            k_left -= 1
        elif t['lane'] == 'expansion':
            e_left -= 1
        elif t['lane'] == 'research':
            r_step = t['detail']['step']
            r_resting = t['detail']['status'] == 'resting'


def verify(state):
    """Replay regulated and planned actions from identical historical inputs."""
    if not any('regulation' in t or 'planning' in t for t in state['trace']):
        return True
    from .unified import MAX_ACTIONS, LANES
    for t, k_left, e_left, r_left, queue, ready_sources, available in history_inputs(state):
        if 'planning' in t:
            from .executive import verify_receipt
            verify_receipt(t, k_left, e_left, r_left, queue, ready_sources, available)
        else:
            saved = t['regulation']
            require(type(saved) is dict and type(saved.get('requested_steps')) is int
                    and 1 <= saved['requested_steps'] <= MAX_ACTIONS,
                    'regulation receipt allowance')
            plan = _plan(t['action']-1, saved['requested_steps'], k_left, e_left,
                         r_left, queue, ready_sources.__contains__)
            require(plan['reason'] == 'dispatch' and canonical(saved) == canonical(receipt(plan)),
                    'regulation forecast receipt mismatch')
            lane = plan['selected']['next_lane']
            require(lane in LANES and t['lane'] == lane
                    and t['scheduling']['eligible'] == [lane],
                    'regulation dispatch mismatch')
            if lane == 'mission':
                require(t['detail']['id'] == plan['selected']['id'],
                        'regulation mission mismatch')
    return True


def describe(view):
    best = view['selected']
    if best is None:
        detail = ('No pending mission fits even the minimum action requirement.'
                  if view['reason'] == 'regulation_budget' else
                  'No dispatch proposed: ' + view['reason'] + '.')
    else:
        detail = (f"Proposed next lane: {best['next_lane']} for {best['id']}; "
                  f"resolution requires {best['minimum_actions']} to "
                  f"{best['maximum_actions']} dispatches ({best['status']}).")
    return (f"Forecast allowance: {view['effective_steps']} actions. "
            f"Pending missions: {len(view['options'])}; "
            f"blocked: {sum(o['status']=='blocked' for o in view['options'])}. "
            + detail + " Bounds concern resolution, not correctness or elapsed time. "
            "Inspection only; an explicit foreground regulated run is required.")
