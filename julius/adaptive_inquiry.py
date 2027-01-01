"""Bounded adaptive evidence investigation from a completed hypothesis.

Contrast probes target observed fragile premises. Coverage probes include
unobserved connecting edges and both directional taxonomy frontiers.
Only lexical cues select unread passages; the native extractor commits
observations. Neither an imagined edge nor a lexical match is knowledge.
"""
from collections import Counter,defaultdict
from .core import canonical,fingerprint,require
from . import knowledge, targeted_inquiry as iq, evidence_challenge as ec
from .knowledge_sources import terms

FORMAT='julius-adaptive-inquiry-v1'
MAX_ACTIONS=32
MAX_RUN_STEPS=8
MAX_NODES=24
MAX_DEPTH=8
MAX_GOALS=96
CONTRAST_STREAK=2

def count(s):return sum('investigation' in t for t in s['trace'])

def previous(s,p):
    return [t['investigation'] for t in s['trace'] if 'investigation' in t and t['investigation']['parent']==p]

def distances(graph,root):
    """Deterministic breadth-first distances with explicit node/depth limits."""
    found={root:0};frontier=[root];truncated=False
    for depth in range(MAX_DEPTH+1):
        nxt=[]
        for a in frontier:
            for b in sorted(graph.get(a,())):
                if b in found:continue
                if depth==MAX_DEPTH or len(found)>=MAX_NODES:
                    truncated=True;continue
                found[b]=depth+1;nxt.append(b)
        if not nxt:break
        frontier=nxt
    return found,truncated

def frontiers(k,p,entries=None):
    spec=iq.spec_for(p['question']);entries=knowledge.catalog(k) if entries is None else entries
    if spec['relation']!='is_a':return dict(forward={},backward={},truncated=False)
    fwd=defaultdict(set);rev=defaultdict(set)
    for e in entries.values():
        c=e['claim']
        # Provisional observations recruit questions, not inferred answers.
        if c['relation']=='is_a' and c['scope']==spec['scope'] and c['polarity'] and e['status']!='disputed':
            fwd[c['subject']].add(c['object']);rev[c['object']].add(c['subject'])
    f,ft=distances(fwd,spec['subject']);b,bt=distances(rev,spec['object'])
    return dict(forward=f,backward=b,truncated=ft or bt)

def goals(k,p):
    """Coverage goals using acquired graph topology, including reverse reach."""
    entries=knowledge.catalog(k);base=iq.spec_for(p['question']);f=frontiers(k,p,entries)
    scope=base['scope'];suffix=' | scope='+scope if scope!='general' else ''
    goals={};truncated=f['truncated']
    def add(question,kind,priority,expected,*,token=None,direction=None):
        nonlocal truncated
        spec=iq.spec_for(question)
        if spec!=expected:return
        key=fingerprint([kind,spec,token,direction])
        if key in goals:return
        if len(goals)>=MAX_GOALS:truncated=True;return
        goals[key]=dict(id=key,question=question,spec=spec,kind=kind,priority=priority,
                        token=token,direction=direction,assessment=iq.info(k,question,entries))
    def taxonomy(a,b,kind,priority):
        if a==b:return
        add('Is '+a+' a '+b+'?'+suffix,kind,priority,
            dict(subject=a,relation='is_a',object=b,scope=scope))
    add(p['question'],'direct',4,base)
    if base['relation']=='is_a':
        start,target=base['subject'],base['object'];F=f['forward'];B=f['backward']
        observed={}
        for e in entries.values():
            c=e['claim']
            if c['scope']==scope and c['relation']=='is_a':
                observed.setdefault((c['subject'],c['object']),[]).append(e['id'])
        # Reserve exact observed premise and both open frontier directions before
        # admitting the potentially quadratic set of hypothetical connections.
        # All priorities, including truncation, are recorded in the forecast.
        relevant=[];adjacent=[]
        for a,b in observed:
            if (a,b)==(start,target):continue
            if a in F and b in B and F[a]+1+B[b]<=MAX_DEPTH:relevant.append((F[a]+B[b],a,b))
            elif a in F or b in B:adjacent.append((min(F.get(a,MAX_DEPTH),B.get(b,MAX_DEPTH)),a,b))
        for _,a,b in sorted(relevant)[:24]:taxonomy(a,b,'observed_premise',3)
        if len(relevant)>24:truncated=True
        for direction,nodes in (('forward',F),('backward',B)):
            for token in sorted(nodes,key=lambda n:(nodes[n],n)):
                # For reverse reach this is an object-side lexical question.
                # The Lookup assessment is not an inferred inverse assertion.
                add('Lookup '+token+suffix,'open_frontier',1,
                    dict(subject=token,relation=None,object=None,scope=scope),token=token,direction=direction)
        gaps=[]
        for a,da in F.items():
            for b,db in B.items():
                # Only recruit a connecting gap between distinct frontier
                # regions. An already connected pair, or an observed reverse
                # edge with the same unordered lexical cues, must not outrank
                # the real premise merely by inventing its inverse.
                if (a!=b and (a,b)!=(start,target) and (a,b) not in observed and (b,a) not in observed and
                        (a not in B or b not in F) and da+1+db<=MAX_DEPTH):
                    gaps.append((da+db,a,b))
        for _,a,b in sorted(gaps):taxonomy(a,b,'bridge_gap',5)
        for _,a,b in sorted(adjacent):taxonomy(a,b,'adjacent_premise',2)
    return dict(frontiers=f,goals=list(goals.values()),truncated=truncated)

def coverage_match(goal,tokens):
    if goal['kind']=='open_frontier':
        scope=goal['spec']['scope']
        return ('@taxonomy' in tokens and terms(goal['token'])<=tokens and
                (scope=='general' or terms(scope)<=tokens))
    return ec.matches(goal['spec'],tokens)

def history_stats(prior):
    attempts=Counter();failures=Counter();streak=0
    for r in prior:
        if r['route']=='coverage':
            g=r['options']['coverage']['goal']['id'];attempts[g]+=1
            if not r['productive']:failures[g]+=1
    for r in reversed(prior):
        if r['route']!='contrast':break
        streak+=1
    return dict(contrast_streak=streak,last_contrast_unproductive=bool(prior and prior[-1]['route']=='contrast' and not prior[-1]['productive']),
                coverage_attempts=dict(attempts),coverage_failures=dict(failures))

def score(goal,source,group,sc,gc,stats):
    return [1 if goal['kind']=='open_frontier' else 3,
            -stats['coverage_failures'].get(goal['id'],0),goal['priority'],
            -stats['coverage_attempts'].get(goal['id'],0),
            int(group not in goal['assessment']['groups']),-gc[group],-sc[source]]

def decide(options,stats):
    if options['contrast'] is None:
        return ('coverage','contrast_unavailable') if options['coverage'] is not None else (None,'no_matching_passage')
    if options['coverage'] is None:return 'contrast','coverage_unavailable'
    if stats['last_contrast_unproductive']:return 'coverage','contrast_no_progress'
    if stats['contrast_streak']>=CONTRAST_STREAK:return 'coverage','coverage_due'
    return 'contrast','discriminating_premise'

def model(k,p):
    before,probes=ec.analysis(k,p)
    return dict(before=before,probes=probes,coverage=goals(k,p))

def exposures(k):
    sc=Counter(x.split(':',1)[0] for x in k['seen'])
    return sc,Counter(k['sources'][src]['group'] for src in (x.split(':',1)[0] for x in k['seen']))

def forecast(s,host,name):
    from .unified import MAX_ACTIONS as TOTAL_ACTIONS
    require(s['identity']==host.identity(),'investigation host identity mismatch')
    p=ec.parent(s,name);k=s['knowledge'];used=count(s)
    remaining=max(0,min(MAX_ACTIONS-used,TOTAL_ACTIONS-s['actions']))
    m=model(k,p);stats=history_stats(previous(s,p));index=iq.lexical_index(host.corpus)
    seen=set(k['seen']);sc,gc=exposures(k)
    candidates=[v for v in host.corpus.passages.values() if v.key not in seen and v.source not in k['revoked']]
    options={'contrast':None,'coverage':None};best={};matched={'contrast':set(),'coverage':set()}
    pairs=dict.fromkeys(options,0)
    if remaining:
        for route,rows,key in (('contrast',m['probes'],'probe'),('coverage',m['coverage']['goals'],'goal')):
            for i,g in enumerate(rows):
                for passage in candidates:
                    tokens=index[passage.key]
                    if route=='contrast':
                        if not ec.matches(g['spec'],tokens):continue
                        rank=ec.rank(g,passage.source,passage.group,sc,gc)
                    else:
                        if not coverage_match(g,tokens):continue
                        rank=score(g,passage.source,passage.group,sc,gc,stats)
                    pairs[route]+=1;matched[route].add(passage.key)
                    order=tuple(-x for x in rank)+(i,passage.key)
                    if route not in best or order<best[route]:
                        best[route]=order
                        options[route]={key:g,'passage':passage.key,'source':passage.source,'group':passage.group,'rank':rank}
    route,decision=decide(options,stats)
    reason=('lifetime_budget' if s['actions']>=TOTAL_ACTIONS else 'investigation_budget' if used>=MAX_ACTIONS else
            'authorized_passages_exhausted' if not candidates else 'no_matching_passage' if route is None else 'dispatch')
    return dict(format=FORMAT,action=s['actions'],parent=p,model=m,model_anchor=fingerprint(m),
                statistics=stats,options=options,route=route,decision=decision,reason=reason,
                selected=options[route] if route is not None else None,index_anchor=iq.index_anchor(host.corpus,index),
                remaining_actions=remaining,used=used,unread_authorized=len(candidates),
                matching_passages={r:len(v) for r,v in matched.items()},matching_pairs=pairs)

def project(s,host,name):
    f=forecast(s,host,name)
    return dict(f,checkpoint_anchor=fingerprint(s),authorization='inspection_only',plan_anchor=fingerprint(f))

def reason_for(plan):
    sel=plan['selected'];g=sel['probe' if plan['route']=='contrast' else 'goal']
    return dict(kind='adaptive-investigation',hypothesis=plan['parent']['id'],hypothesis_receipt=plan['parent']['receipt'],
                route=plan['route'],question=g['question'],plan_anchor=fingerprint(plan))

def feedback(k,p,before,front,route,selected):
    after=ec.assessment(k,p);new_front=frontiers(k,p)
    g=selected['probe' if route=='contrast' else 'goal'];observed=iq.info(k,g['question'])
    transition=iq.transition(g['assessment'],observed);effect=ec.effect(before,after)
    # Complete truth or objective confidence is not inferred from an acquisition.
    productive=(effect!='no_relevant_change' or transition!='no_relevant_change' or front!=new_front)
    return dict(after=after,frontier_after=new_front,probe_after=observed,transition=transition,effect=effect,productive=productive)

def receipt(plan,k):
    return dict(format=FORMAT,parent=plan['parent'],model_anchor=plan['model_anchor'],plan_anchor=fingerprint(plan),
                index_anchor=plan['index_anchor'],statistics=plan['statistics'],options=plan['options'],
                route=plan['route'],decision=plan['decision'],before=plan['model']['before'],
                frontier_before=plan['model']['coverage']['frontiers'],
                **feedback(k,plan['parent'],plan['model']['before'],plan['model']['coverage']['frontiers'],plan['route'],plan['selected']))

def verify(s):
    events=[t for t in s['trace'] if 'investigation' in t]
    require(len(events)<=MAX_ACTIONS,'investigation lifetime capacity')
    for t in events:
        a=t['action'];r=t['investigation'];p=ec.parent(s,r['parent']['id'],a-1)
        require(p==r['parent'] and r['format']==FORMAT and t['lane']=='knowledge' and t['scheduling']['eligible']==['knowledge'] and
                all(iq._digest(r[x]) for x in ('model_anchor','plan_anchor','index_anchor')) and set(r['options'])=={'contrast','coverage'},
                'investigation receipt binding')
        before=iq.snapshot_after(s,a-1);after=iq.snapshot_after(s,a)
        m=model(before,p);stats=history_stats(previous(dict(s,trace=s['trace'][:a-1]),p))
        require(fingerprint(m)==r['model_anchor'] and m['before']==r['before'] and m['coverage']['frontiers']==r['frontier_before'] and
                stats==r['statistics'],'investigation model replay')
        sc,gc=exposures(before)
        for route,key,rows in (('contrast','probe',m['probes']),('coverage','goal',m['coverage']['goals'])):
            opt=r['options'][route]
            if opt is None:continue
            require(set(opt)=={key,'passage','source','group','rank'} and opt[key] in rows,'investigation candidate binding')
            src=before['sources'].get(opt['source'])
            require(src is not None and src['group']==opt['group'] and opt['source'] not in before['revoked'] and
                    opt['passage'].startswith(opt['source']+':') and opt['passage'] not in before['seen'],'investigation candidate authorization')
            expected=ec.rank(opt[key],opt['source'],opt['group'],sc,gc) if route=='contrast' else score(opt[key],opt['source'],opt['group'],sc,gc,stats)
            require(opt['rank']==expected,'investigation candidate arithmetic')
        route,decision=decide(r['options'],stats)
        require(route is not None and route==r['route'] and decision==r['decision'],'investigation route replay')
        opt=r['options'][route];g=opt['probe' if route=='contrast' else 'goal']
        require(fingerprint(before)==t['before'] and fingerprint(after)==t['after'] and len(after['seen'])==len(before['seen'])+1 and
                after['seen'][-1]==opt['passage']==t['detail']['passage'],'investigation acquisition continuity')
        event=after['trace'][-1]
        require(event['reason']==dict(kind='adaptive-investigation',hypothesis=p['id'],hypothesis_receipt=p['receipt'],
                route=route,question=g['question'],plan_anchor=r['plan_anchor']) and event['outcome']==t['detail']['outcome'],
                'investigation acquisition ledger')
        expected=feedback(after,p,m['before'],m['coverage']['frontiers'],route,opt)
        require(all(r.get(key)==value for key,value in expected.items()) and set(r)=={
            'format','parent','model_anchor','plan_anchor','index_anchor','statistics','options','route','decision','before','frontier_before',*expected},
                'investigation feedback replay')
    n=sum(t['lane']=='knowledge' for t in s['trace']);suffix=s['knowledge']['trace'][-n:] if n else []
    require([e['passage'] for e in suffix if e.get('reason',{}).get('kind')=='adaptive-investigation']==[t['detail']['passage'] for t in events],
            'investigation acquisition inventory')
    return True

def audit(s,host):
    from copy import deepcopy
    require(s['identity']==host.identity(),'investigation audit host identity mismatch')
    records=[]
    for t in s['trace']:
        if 'investigation' not in t:continue
        i=t['action']-1;before=iq.snapshot_after(s,i);r=t['investigation']
        historical=dict(s,knowledge=before,actions=i,trace=s['trace'][:i])
        plan=forecast(historical,host,r['parent']['id'])
        require(plan['reason']=='dispatch' and fingerprint(plan)==r['plan_anchor'] and plan['options']==r['options'] and
                plan['index_anchor']==r['index_anchor'],'investigation host ranking replay')
        k=deepcopy(before);passage=host.corpus.passages[plan['selected']['passage']]
        require(knowledge.step(k,host.corpus,selection=(passage,reason_for(plan))) and fingerprint(k)==t['after'] and
                receipt(plan,k)==r,'investigation host acquisition replay')
        records.append(dict(action=t['action'],passage=passage.key,route=plan['route'],plan_anchor=r['plan_anchor']))
    return dict(format=FORMAT,checkpoint_anchor=fingerprint(s),verified_actions=len(records),records=records,
                index_anchor=iq.index_anchor(host.corpus))

def history(s):
    rows=[dict(action=t['action'],**t['investigation']) for t in s['trace'] if 'investigation' in t]
    return dict(format=FORMAT,checkpoint_anchor=fingerprint(s),actions=len(rows),remaining=MAX_ACTIONS-len(rows),
                routes=dict(Counter(x['route'] for x in rows)),history=rows)

def describe(view):
    if not view['history']:return 'No committed adaptive investigations. Explicit foreground authorization is required.'
    r=view['history'][-1]
    return (f"{view['actions']} committed investigations, {view['remaining']} remaining. "
            f"Latest route: {r['route']}; observed effect: {r['effect'].replace('_',' ')}. "
            'The original hypothesis remains unchanged; lexical coverage is not proof of completeness.')
