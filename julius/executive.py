"""Finite executive portfolio planning over typed, authorized mission dependencies.

Search shared prerequisite sets, then optimize ordered user priorities and
completion count within each set. Only successful dispatches to resolution
(including abstention) are bounded, never correctness or elapsed time.
"""
from .core import canonical, fingerprint, require

FORMAT = 'julius-executive-plan-v1'
GATES = ('knowledge', 'expansion', 'research')
DEFAULT_STEPS = 32


def validate_priorities(priorities, available):
    """User-controlled ordered mission IDs; no implied or invented priorities."""
    from .unified import MAX_MISSIONS
    require(type(priorities) in (list, tuple) and len(priorities) <= MAX_MISSIONS
            and all(type(p) is str and p in available for p in priorities)
            and len(set(priorities)) == len(priorities), 'executive priority IDs')
    return list(priorities)


def _inventory(queue, k, e, r, ready_sources):
    """Pending graph: at most three shared gates and one pending root per mission."""
    ids = {m['request']['id'] for m in queue}
    result = {}
    for m in queue:
        q = m['request'];kind = q['kind']
        needs = []
        source = None
        if kind in ('knowledge', 'association') and k:
            needs.append('knowledge')
        elif kind == 'review':
            if k:needs.append('knowledge')
            if q['source'] in ids:source=q['source']
        elif kind in ('synthesis', 'understanding') and e:
            needs.append('expansion')
        elif kind == 'understanding_transfer' and q['source'] in ids:
            source = q['source']
            if e:needs.append('expansion')
        elif kind == 'research' and q['source'] not in ready_sources:
            require(r > 0, 'executive research allowance')
            if e:needs.append('expansion')
            needs.append('research')
        result[q['id']] = dict(id=q['id'], kind=kind, sequence=m['sequence'],
                               gates=needs, source=source)
    return result


def _choose_ids(inventory, gates, capacity, priorities):
    """Exact lexicographic selection given fixed paid gates.

    Each dispatch costs one, with at most one mandatory pending source. Higher
    priority inclusion dominates every lower priority. Include its entire
    closure if it fits; later choices cannot make a rejected closure fit
    without displacing a higher priority. Fill remaining slots in sequence
    order, where source missions always precede dependent transfers.
    """
    available = {name for name, item in inventory.items()
                 if set(item['gates']) <= gates}
    selected = set()
    for name in priorities:
        if name not in available:continue
        root = inventory[name]['source']
        closure = {name} | ({root} if root is not None else set())
        require(closure <= available, 'executive source gate mismatch')
        if len(selected | closure) <= capacity:selected |= closure
    for name, item in inventory.items():
        if len(selected) >= capacity:break
        if name not in available or name in selected:continue
        require(item['source'] is None or item['source'] in selected,
                'executive source ordering')
        selected.add(name)
    return [name for name in inventory if name in selected]


def _focus(inventory, names, priorities):
    """Choose a priority goal or earliest queued goal, then its next real action."""
    target = next((name for name in priorities if name in names), names[0])
    item = inventory[target]
    prerequisite = item['source']
    dispatch = inventory[prerequisite] if prerequisite is not None else item
    if dispatch['gates']:
        return dict(goal=target, next_lane=dispatch['gates'][0], next_mission=None)
    return dict(goal=target, next_lane='mission', next_mission=dispatch['id'])


def _plan(action, steps, k, e, r, queue, ready_sources, available, priorities):
    """Enumerate at most eight gate sets; no exponential mission-subset search."""
    from .unified import MAX_ACTIONS
    require(type(steps) is int and 0 <= steps <= MAX_ACTIONS
            and type(action) is int and 0 <= action <= MAX_ACTIONS
            and all(type(v) is int and v >= 0 for v in (k, e, r)),
            'executive action budget')
    priorities = validate_priorities(priorities, available)
    inventory = _inventory(queue, k, e, r, ready_sources)
    cap = min(steps, MAX_ACTIONS-action)
    costs = dict(knowledge=k, expansion=e, research=r)
    active = {g for item in inventory.values() for g in item['gates']}
    alternatives = []
    for mask in range(1 << len(GATES)):
        gates = {g for i, g in enumerate(GATES) if mask & (1 << i)}
        if not gates <= active or ('research' in gates and e and 'expansion' not in gates):
            continue
        overhead = sum(costs[g] for g in gates)
        lower_overhead = overhead-(r-1 if 'research' in gates else 0)
        names = (_choose_ids(inventory, gates, cap-overhead, priorities)
                 if overhead < cap else [])
        used = {g for name in names for g in inventory[name]['gates']}
        status = ('unfunded' if overhead >= cap else
                  'unused' if used != gates or not names else 'bounded')
        alternatives.append(dict(gates=[g for g in GATES if g in gates],
                                 overhead_min=lower_overhead, overhead_max=overhead,
                                 status=status, missions=names,
                                 minimum_actions=lower_overhead+len(names),
                                 maximum_actions=overhead+len(names),
                                 priority_vector=[p in names for p in priorities]))
    bounded = [a for a in alternatives if a['status']=='bounded']
    def objective(a):
        return (tuple(a['priority_vector']), len(a['missions']), -a['maximum_actions'],
                tuple(-inventory[name]['sequence'] for name in a['missions']))
    best = max(bounded, key=objective, default=None)
    # Expose single-subject uncertain routes even when a bounded portfolio
    # wins, so the caller can inspect the tradeoff without implying joint
    # early closure or promising an answer.
    uncertain = []
    for name, item in inventory.items():
        if 'research' not in item['gates']:continue
        overhead = sum(costs[g] for g in item['gates'])
        lower = overhead-r+2 # one research dispatch + one mission
        upper = overhead+1
        if lower <= cap < upper:
            uncertain.append(dict(gates=item['gates'], overhead_min=lower-1,
                                  overhead_max=upper-1, status='uncertain',
                                  missions=[name], minimum_actions=lower,
                                  maximum_actions=upper,
                                  priority_vector=[p==name for p in priorities]))
    if best is None:
        best = max(uncertain,key=objective,default=None)
    selected = (dict(best, **_focus(inventory,best['missions'],priorities))
                if best is not None else None)
    reason = ('lifetime_budget' if action==MAX_ACTIONS else
              'missions_complete' if not inventory else 'action_budget' if steps==0 else
              'planning_budget' if selected is None else 'dispatch')
    return dict(format=FORMAT, action=action, requested_steps=steps,
                effective_steps=cap, lifetime_remaining=MAX_ACTIONS-action,
                priorities=priorities, graph=list(inventory.values()), gate_costs=costs,
                alternatives=alternatives, uncertain_options=uncertain, selected=selected, reason=reason)


def forecast(state, steps=DEFAULT_STEPS, priorities=()):
    """Use one validated committed snapshot. No mutation or host calls."""
    from . import unified
    queue=unified.pending(state);r=state['research']
    ready_sources={m['request']['source'] for m in queue
                   if m['request']['kind']=='research' and unified.ready(state,m)}
    plan=_plan(state['actions'],steps,state['knowledge_total']-len(state['knowledge']['seen']),
               len(state['expansion']['round_hashes'])-state['expansion']['round'],
               state['research_limit']-(r['step'] if r is not None else 0),
               queue,ready_sources,state['missions'],priorities)
    selected=plan['selected']
    if selected is not None:
        require(selected['next_lane'] in unified.eligible(state),'executive lane unavailable')
        if selected['next_lane']=='mission':
            require(unified.ready(state,state['missions'][selected['next_mission']]),
                    'executive mission unavailable')
    return plan


def project(state, steps=DEFAULT_STEPS, priorities=()):
    view=forecast(state,steps,priorities)
    view['checkpoint_anchor']=fingerprint(state)
    view['authorization']='inspection_only'
    view['plan_anchor']=fingerprint(view)
    return view


def receipt(plan):
    selected=plan['selected']
    require(plan['reason']=='dispatch' and selected is not None,'executive requires a dispatch')
    return dict(format=FORMAT,requested_steps=plan['requested_steps'],priorities=plan['priorities'],
                next_lane=selected['next_lane'],next_mission=selected['next_mission'],
                goal=selected['goal'],target_count=len(selected['missions']),
                minimum_actions=selected['minimum_actions'],maximum_actions=selected['maximum_actions'],
                status=selected['status'],plan_anchor=fingerprint(plan))


def verify_receipt(t, k, e, r, queue, ready_sources, available):
    """Recompute the entire portfolio from the retained pre-action facts."""
    from .unified import MAX_ACTIONS
    saved=t['planning']
    require(type(saved) is dict and type(saved.get('requested_steps')) is int
            and 1<=saved['requested_steps']<=MAX_ACTIONS and type(saved.get('priorities')) is list,
            'executive receipt allowance')
    plan=_plan(t['action']-1,saved['requested_steps'],k,e,r,queue,ready_sources,available,saved['priorities'])
    require(plan['reason']=='dispatch' and canonical(saved)==canonical(receipt(plan)),
            'executive portfolio receipt mismatch')
    lane=plan['selected']['next_lane']
    require(t['lane']==lane and t['scheduling']['eligible']==[lane],
            'executive portfolio lane mismatch')
    if lane=='mission':
        require(t['detail']['id']==plan['selected']['next_mission'],'executive portfolio mission mismatch')
    return True


def describe(view):
    selected=view['selected']
    if selected is None:
        detail=f"No dispatch proposed: {view['reason']}."
    else:
        detail=(f"Selected {len(selected['missions'])} mission(s) ({selected['status']}), "
                f"requiring {selected['minimum_actions']} to {selected['maximum_actions']} dispatches. "
                f"Next lane: {selected['next_lane']} for {selected['goal']}.")
    return (f"Executive forecast: {view['effective_steps']} action allowance; "
            f"{len(view['alternatives'])} shared prerequisite alternatives. "
            +detail+" Bounds apply to resolution, not correctness or elapsed time. "
            "Inspection only; explicit foreground planned execution is required.")
