"""Cooperative cognitive runtime: one bounded scheduler, transactional state and missions.

The hosts still own observations and validation partitions. No generated executable
code, target-label ingestion, network access, or autonomous background service.
"""
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
import re

from .core import canonical,fingerprint,require
from . import asc,expansion,knowledge
from .asc_world import normalize
from .asc_models import evaluate
from .expansion_programs import solve,predict,candidate,DEFAULT_BUDGET
from .unified_compute import COUNTERS
from .cognitive_workspace import ControlFrame, LANES, POLICIES, FAIR_AGE

MAX_ACTIONS=4096
MAX_MISSIONS=64


@dataclass(frozen=True)
class Hosts:
    corpus: object
    curriculum: object
    world: object

    def identity(self):
        return dict(knowledge=fingerprint(self.corpus.sources),
                    expansion=self.curriculum.identity,research=self.world.identity)


def initial(host,policy='adaptive',research_limit=64,per_source=10,internal_limit=8,budget=DEFAULT_BUDGET,
            knowledge_seed=None,expansion_seed=None,research_seed=None):
    require(policy in POLICIES and type(research_limit) is int and 0<=research_limit<=asc.MAX_STEPS,
            'scheduler/research limit')
    # Validate ASC policy without performing any observation or audit.
    preliminary=asc.new_state(host.world,per_source=per_source,internal_limit=internal_limit)
    specs={n:dict(kind=v['kind'],schema=v['schema']) for n,v in preliminary['sources'].items()}
    state=dict(schema=1,identity=host.identity(),policy=policy,research_limit=research_limit,
                per_source=per_source,internal_limit=internal_limit,source_specs=specs,
                knowledge=knowledge.initial(host.corpus),knowledge_total=len(host.corpus.passages),
                expansion=expansion.fresh_state(host.curriculum,budget),research=None,
                missions={},trace=[],age=dict.fromkeys(LANES,0),reward=dict.fromkeys(LANES,0),
                cursor=0,actions=0,compute=dict.fromkeys(COUNTERS,0),imports={})
    if knowledge_seed is not None:
        from .knowledge_store import decode
        k=decode((canonical(knowledge_seed),fingerprint(knowledge_seed)))
        require(k['sources']==host.corpus.sources and set(k['seen'])<=host.corpus.passages.keys() and
                set(k['revoked'])<=k['sources'].keys(),'imported knowledge corpus mismatch')
        for e in k['evidence']:
            require(e['passage'] in k['seen'],'unobserved imported evidence')
            p=host.corpus.passages[e['passage']]
            require(all(e[key]==value for key,value in p.provenance().items()) and
                    e['claim']==knowledge.extract(p)[0] and e['wording']==knowledge.wording(p),
                    'imported evidence does not match authorized source')
        state['knowledge']=k
        state['knowledge_total']=len(set(k['seen']) | {key for key,p in host.corpus.passages.items()
                                                       if p.source not in k['revoked']})
        state['imports']['knowledge']=fingerprint(k)
    if expansion_seed is not None:
        from .expansion_store import decode
        e=decode((canonical(expansion_seed),fingerprint(expansion_seed)))
        require(e['dataset']==host.curriculum.identity and e['round_hashes']==host.curriculum.round_hashes and
                e['holdout_hash']==host.curriculum.holdout_hash and e['budget']==budget,
                'imported expansion curriculum/budget mismatch')
        state['expansion']=e;state['imports']['expansion']=fingerprint(e)
    if research_seed is not None:
        r=deepcopy(research_seed)
        require(expansion_done(state) and r['schema']==1 and r['dataset']==host.world.identity and
                r['external']==host.world.identities and r['per_source']==per_source and
                r['internal_limit']==internal_limit and len(r['trace'])==r['step']<=research_limit and
                r.get('capability_anchor')==fingerprint(state['expansion']['library']) and
                fingerprint(r.get('capabilities'))==r['capability_anchor'] and
                all(fingerprint(v.get('capabilities'))==r['capability_anchor'] for v in r['sources'].values()),
                'imported research must match the completed expansion library, world and budgets')
        state['research']=r;state['imports']['research']=fingerprint(r)
    state['base_anchors']={lane:fingerprint(state[lane]) for lane in LANES if lane!='mission'}
    return state


def validated_integrated(request):
    from .live import Batch,LIMITS
    from .core import normalize as live_normalize
    require(type(request) is dict and set(request)=={'domain','train','audit','pool','targets'},
            'integrated request fields')
    domain=request['domain'];require(domain in LIMITS,'integrated domain')
    limits=LIMITS[domain]
    train,audit,pool,targets=[request[k] for k in ('train','audit','pool','targets')]
    require(all(type(v) is list for v in (train,audit,pool,targets)) and
            1<=len(train)<=64 and 1<=len(audit) and 2<=len(pool) and 1<=len(targets) and
            len(audit)+len(pool)+len(targets)<=limits.inputs and
            len(train)+len(audit)+2<=limits.labels,'integrated partition limits')
    def pair(r):
        require(type(r) is list and len(r)==2,'integrated training row')
        return [live_normalize(domain,r[0]),live_normalize(domain,r[1],answer=True)]
    train,audit,pool=map(lambda rows:[pair(r) for r in rows],(train,audit,pool))
    targets=[live_normalize(domain,x) for x in targets]
    inputs=[x for x,y in audit+pool]+targets
    require(len(set(inputs+[x for x,y in train]))==len(inputs)+len(train),'integrated input overlap')
    # Exercise the exact pinned engine boundary's validation before queue admission.
    Batch(context='unified-validation',domain=domain,root='host',training=train,inputs=inputs,
          audit=tuple(range(len(audit))),pool=tuple(range(len(audit),len(audit)+len(pool))),
          targets=tuple(range(len(audit)+len(pool),len(inputs))),methods=('projection',))
    return dict(domain=domain,train=train,audit=audit,pool=pool,targets=targets)


def clean_mission(raw,state):
    require(type(raw) is dict and 'id' in raw and 'kind' in raw,'mission fields')
    name=raw['id'];kind=raw['kind']
    require(type(name) is str and re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}',name),'mission identifier')
    if kind=='association':
        require({'id','kind','cue','target'}<=set(raw)<={'id','kind','cue','target','scope','max_hops'},
                'association mission fields')
        from .association import request
        return dict(id=name,kind=kind,**request(raw['cue'],raw['target'],raw.get('scope','general'),
                                               raw.get('max_hops',4)))
    if kind=='semantic':
        require(set(raw)=={'id','kind','question'},'semantic mission fields')
        q=raw['question']
        require(type(q) is str and 0<len(q.strip())<=600,'semantic question length')
        from .universal_semantics import analyze
        require(analyze(q,{})['intent']=='question','semantic mission requires a question')
        return dict(id=name,kind=kind,question=q)
    if kind=='hypothesis':
        require(set(raw) in ({'id','kind','question'},{'id','kind','question','withdrawals'}),'hypothesis mission fields')
        from .hypothesis import request
        return dict(id=name,kind=kind,**request(raw['question'],raw.get('withdrawals',2)))
    if kind=='review':
        require(set(raw)=={'id','kind','source'},'review mission fields')
        source=raw['source']
        require(type(source) is str and source in state['missions'],'review source must be previously submitted')
        require(state['missions'][source]['request']['kind']=='semantic','review source kind')
        return dict(id=name,kind=kind,source=source)
    if kind=='knowledge':
        require(set(raw)=={'id','kind','question'},'knowledge mission fields')
        q=raw['question']
        require(type(q) is str and 0<len(q.strip())<=600,'question length')
        # Reuse the real query's normalization/field constraints, never execute text.
        knowledge.query(state['knowledge'],q)
        return dict(id=name,kind=kind,question=q)
    if kind=='lifelong':
        from .lifelong import clean
        return clean(raw)
    if kind=='population':
        from .population_mission import clean
        return clean(raw)
    if kind=='integrated':
        require(set(raw)=={'id','kind','request'},'integrated mission fields')
        return dict(id=name,kind=kind,request=validated_integrated(raw['request']))
    if kind=='research':
        require(set(raw)=={'id','kind','source','targets'},'research mission fields')
        source=raw['source']
        require(type(source) is str,'research source name')
        specs=state['source_specs'] if state['research'] is None else state['research']['sources']
        require(source in specs,'unknown research source')
        spec=specs[source];domain=spec['kind']
        require(type(raw['targets']) is list and 1<=len(raw['targets'])<=32,'research target limit')
        targets=[normalize(domain,x) for x in raw['targets']]
        if domain=='numeric':require(all(len(x)==spec['schema'][0] for x in targets),'research target arity')
        return dict(id=name,kind=kind,source=source,targets=targets)
    if kind=='understanding':
        require(set(raw) in ({'id','kind','domain','train','targets'},{'id','kind','domain','train','targets','budget'}),'understanding mission fields')
        from .understanding import clean_request
        rows,targets,budget=clean_request(raw['domain'],raw['train'],raw['targets'],raw.get('budget'))
        return dict(id=name,kind=kind,domain=raw['domain'],train=rows,targets=targets,budget=budget)
    if kind=='understanding_transfer':
        require(set(raw)=={'id','kind','source','targets'},'understanding transfer fields')
        from .understanding import normalize as concept_normalize
        source=raw['source']
        require(type(source) is str and source in state['missions'],'transfer source must be previously submitted')
        prior=state['missions'][source]
        require(prior['request']['kind']=='understanding','transfer source kind')
        domain=prior['request']['domain']
        require(type(raw['targets']) is list and 1<=len(raw['targets'])<=64,'transfer targets')
        targets=[concept_normalize(domain,x) for x in raw['targets']]
        if domain=='numeric':require(all(len(x)==len(prior['request']['train'][0][0]) for x in targets),'transfer arity')
        return dict(id=name,kind=kind,source=source,targets=targets)
    require(kind=='synthesis' and set(raw)=={'id','kind','domain','train','targets'},'synthesis mission fields')
    domain=raw['domain'];require(domain in ('numeric','grid'),'synthesis domain')
    require(type(raw['train']) is list and 4<=len(raw['train'])<=64 and
            type(raw['targets']) is list and 1<=len(raw['targets'])<=64,'synthesis row limits')
    rows=[];seen=set();colors=set();arity=None
    for row in raw['train']:
        require(type(row) is list and len(row)==2,'training row')
        x,y=normalize(domain,row[0]),normalize(domain,row[1],True)
        key=canonical(x);require(key not in seen,'duplicate training input');seen.add(key)
        if domain=='numeric':
            arity=arity or len(x);require(len(x)==arity,'mixed numeric arity')
        else:colors.update(v for g in (x,y) for r in g for v in r)
        rows.append([x,y])
    targets=[normalize(domain,x) for x in raw['targets']]
    require(all(canonical(x) not in seen for x in targets) and
            len({canonical(x) for x in targets})==len(targets),'targets overlap training or each other')
    if domain=='numeric':require(all(len(x)==arity for x in targets),'target arity')
    return dict(id=name,kind=kind,domain=domain,train=rows,targets=targets)


def submit(state,raw):
    require(type(raw) is list and 1<=len(raw)<=MAX_MISSIONS,'mission batch limit')
    require(len(state['missions'])+len(raw)<=MAX_MISSIONS,'lifetime mission capacity')
    # Validate every item before changing state. No partially accepted batch.
    items=[clean_mission(r,state) for r in raw]
    ids=[r['id'] for r in items]
    require(len(set(ids))==len(ids) and not set(ids)&state['missions'].keys(),'duplicate mission id')
    from .metacognition import MAX_REVIEWS
    reviews=[r['source'] for r in items if r['kind']=='review']
    reviews += [m['request']['source'] for m in state['missions'].values() if m['request']['kind']=='review']
    require(len(reviews)<=MAX_REVIEWS and len(set(reviews))==len(reviews),'review capacity or duplicate source')
    from .hypothesis import MAX_HYPOTHESES
    require(sum(r['kind']=='hypothesis' for r in items)+sum(m['request']['kind']=='hypothesis'
            for m in state['missions'].values())<=MAX_HYPOTHESES,'hypothesis mission capacity')
    from .population_mission import MAX_MISSIONS as MAX_POPULATION_MISSIONS
    require(sum(r['kind']=='population' for r in items)+sum(m['request']['kind']=='population'
            for m in state['missions'].values())<=MAX_POPULATION_MISSIONS,'population mission capacity')
    from .lifelong import check_queue
    check_queue([m['request'] for m in state['missions'].values()]+items)
    for request in items:
        # JSON-normalize once so roundtrip and in-process execution are identical.
        import json
        request=json.loads(canonical(request))
        state['missions'][request['id']]=dict(request=request,submitted_at=state['actions'],
                sequence=len(state['missions']),status='pending',result=None,receipt=None)


def knowledge_done(s):return len(s['knowledge']['seen'])>=s['knowledge_total']
def expansion_done(s):return s['expansion']['round']>=len(s['expansion']['round_hashes'])
def research_done(s):
    return s['research_limit']==0 or (s['research'] is not None and
          (s['research']['status']=='resting' or s['research']['step']>=s['research_limit']))


def pending(s):
    return sorted((m for m in s['missions'].values() if m['status']=='pending'),key=lambda m:m['sequence'])


def ready(s,m):
    r=m['request'];kind=r['kind']
    if kind in ('integrated','semantic','hypothesis','population','lifelong'):return True
    if kind in ('knowledge','association'):return knowledge_done(s)
    if kind in ('synthesis','understanding'):return expansion_done(s)
    if kind=='review':return knowledge_done(s) and s['missions'][r['source']]['status']=='complete'
    if kind=='understanding_transfer':return s['missions'][r['source']]['status']=='complete'
    if kind=='research':
        return research_done(s) or (s['research'] is not None and
                    s['research']['sources'][r['source']]['closed'])
    raise ValueError('invalid mission kind')


def eligible(s):
    result=[]
    if not knowledge_done(s):result.append('knowledge')
    if not expansion_done(s):result.append('expansion')
    if expansion_done(s) and not research_done(s):result.append('research')
    if any(ready(s,m) for m in pending(s)):result.append('mission')
    return result


def control_frame(s):
    """One executive decision input shared by the scheduler and observers."""
    lanes=eligible(s)
    demand=Counter()
    for m in pending(s):
        kind=m['request']['kind']
        if ready(s,m):demand['mission']+=1
        elif kind in ('knowledge','association') or (kind=='review' and not knowledge_done(s)):demand['knowledge']+=1
        elif kind in ('synthesis','understanding') or (kind=='research' and not expansion_done(s)):demand['expansion']+=1
        elif kind=='research':demand['research']+=1
    return ControlFrame.from_state(s, lanes, demand)


def choose(s):
    return control_frame(s).decision()


def prediction_status(values):
    n=sum(v is not None for v in values)
    return 'answered' if n==len(values) else 'partial' if n else 'withheld'


def research_result(s,source,targets):
    r=s['research']['sources'].get(source) if s['research'] is not None else None
    if not r or not r['discovery']:
        return dict(status='withheld',source=source,reason='No audit-approved model for this subject.',
                    predictions=[dict(input=x,answer=None) for x in targets],model_relative=None)
    discovery=r['discovery']
    values=[]
    for x in targets:
        try:
            y=evaluate(r['kind'],discovery['program'],x)
            y=normalize(r['kind'],y,True) if y is not None else None
        except (ValueError,TypeError,IndexError,KeyError,OverflowError):y=None
        values.append(y)
    return dict(status=prediction_status(values),source=source,model_relative=r['origin'] is not None,
                discovery=deepcopy(discovery),observations=len(r['rows']),
                capability_anchor=s['research'].get('capability_anchor'),
                predictions=[dict(input=x,answer=y) for x,y in zip(targets,values,strict=True)])


def run_mission(s,m,memo=None):
    request=m['request'];kind=request['kind']
    if kind=='association':
        from .association import evaluate,empty,request as association_request
        require(knowledge_done(s),'association requires completed knowledge acquisition')
        query=association_request(request['cue'],request['target'],request['scope'],request['max_hops'])
        source,result,memory=evaluate(s['knowledge'],s.get('association_memory',empty()),query,s['actions']+1)
        # The memory and mission receipt are committed together by UnifiedStore.
        s['association_memory']=memory
    elif kind=='semantic':
        from .metacognition import resolve_semantic
        source,result=resolve_semantic(s['knowledge'],request['question'])
    elif kind=='hypothesis':
        from .hypothesis import evaluate
        source,result=evaluate(s['knowledge'],request['question'],request['withdrawals'])
    elif kind=='review':
        from .metacognition import evaluate
        source,result=evaluate(s,request['source'])
    elif kind=='knowledge':
        source=fingerprint(s['knowledge'])
        result=knowledge.query(s['knowledge'],request['question'])
    elif kind=='synthesis':
        e=s['expansion'];domain=request['domain'];rows=request['train']
        schema=[len(rows[0][0])] if domain=='numeric' else sorted({
            v for x,y in rows for g in (x,y) for r in g for v in r})
        fits=solve(domain,schema,rows,e['library'],'adaptive',e['budget'])
        models=fits['models'];values=[predict(domain,models,x) for x in request['targets']]
        source=fingerprint(e)
        result=dict(status=prediction_status(values),library_anchor=fingerprint(e['library']),
                    matching_models=len(models),representative=candidate(domain,models),
                    search={k:v for k,v in fits.items() if k!='models'},
                    predictions=[dict(input=x,answer=y) for x,y in zip(request['targets'],values,strict=True)])
    elif kind=='understanding':
        from .understanding import solve as understand
        e=s['expansion'];source=fingerprint(e)
        result=understand(request['domain'],request['train'],request['targets'],e['library'],request['budget'])
    elif kind=='understanding_transfer':
        from .understanding import reuse
        prior=s['missions'][request['source']];source=prior['receipt']
        result=reuse(prior['result']['model'],request['targets'])
    elif kind=='lifelong':
        from .lifelong import evaluate
        from .neural_plasticity import Resident
        resident=getattr(memo,'lifelong_resident',None)
        if resident is None:
            resident=Resident()
            if memo is not None:memo.lifelong_resident=resident
        source,result,memory=evaluate(s.get('neural_memory'),request,resident)
        s['neural_memory']=memory
    elif kind=='population':
        from .population_mission import evaluate
        source,result=evaluate(request)
    elif kind=='research':
        source=fingerprint(s['research'])
        result=research_result(s,request['source'],request['targets'])
    else:
        from .bundled import infer,MANIFEST_SHA256
        source=MANIFEST_SHA256
        result=infer(request['request'])
        result=dict(status=prediction_status([d['combined'] for d in result['decisions']]),**result)
    # Every result is tied to its input, exact source snapshot and logical turn.
    import json
    result=json.loads(canonical(result))
    m.update(status='complete',result=result,source_anchor=source,completed_at=s['actions']+1)
    m['receipt']=fingerprint([request,source,result,m['completed_at']])
    return dict(id=request['id'],source_anchor=source,result_status=result['status'],receipt=m['receipt'])


def step(s,host,memo,*,regulation_budget=None,planning_budget=None,priorities=(),inquiry=False,challenge=None,investigation=None):
    require(s['identity']==host.identity() and s['actions']<MAX_ACTIONS,'host scope or lifetime budget')
    frame=control_frame(s)
    require(type(inquiry) is bool and sum((regulation_budget is not None,planning_budget is not None,inquiry,challenge is not None,investigation is not None))<=1
            and (planning_budget is not None or not priorities),'exclusive executive modes')
    regulated = None
    planned = None
    inquiry_plan = None
    challenge_plan = None
    investigation_plan = None
    if investigation is not None:
        from .adaptive_inquiry import forecast
        from dataclasses import replace
        investigation_plan=forecast(s,host,investigation)
        if investigation_plan['reason']!='dispatch':return False
        frame=replace(frame,eligible=('knowledge',))
    elif challenge is not None:
        from .evidence_challenge import forecast
        from dataclasses import replace
        challenge_plan=forecast(s,host,challenge)
        if challenge_plan['reason']!='dispatch':return False
        frame=replace(frame,eligible=('knowledge',))
    elif inquiry:
        from .targeted_inquiry import forecast
        from dataclasses import replace
        inquiry_plan=forecast(s,host)
        if inquiry_plan['reason']!='dispatch':return False
        frame=replace(frame,eligible=('knowledge',))
    elif planning_budget is not None:
        from .executive import forecast, receipt
        from dataclasses import replace
        plan=forecast(s,planning_budget,priorities)
        if plan['reason']!='dispatch':return False
        planned=receipt(plan)
        frame=replace(frame,eligible=(planned['next_lane'],))
    elif regulation_budget is not None:
        from .regulation import forecast, receipt
        plan = forecast(s, regulation_budget)
        if plan['reason'] != 'dispatch':return False
        regulated = receipt(plan)
        # Admission narrows the existing executive frame for this authorized
        # action only. No independent dispatch path or change to engine audits.
        from dataclasses import replace
        frame = replace(frame, eligible=(plan['selected']['next_lane'],))
    lane,why=frame.decision()
    if lane is None:return False
    before=memo.stats();event=dict(action=s['actions']+1,lane=lane,scheduling=why)
    if regulated is not None:
        # Keep the admission marker in the separately replayed scheduler
        # receipt, so dropping only the forecast receipt cannot silently
        # turn a regulated action into a legacy action.
        event['scheduling']['admission']='regulated'
        event['regulation']=regulated
    if planned is not None:
        event['scheduling']['admission']='planned'
        event['planning']=planned
    if inquiry_plan is not None:
        event['scheduling']['admission']='inquiry'
    if challenge_plan is not None:
        event['scheduling']['admission']='challenge'
    if investigation_plan is not None:
        event['scheduling']['admission']='investigation'
    with memo.scope():
        if lane=='knowledge':
            k=s['knowledge'];prior=len(k['evidence']);event['before']=fingerprint(k)
            if investigation_plan is not None:
                from .adaptive_inquiry import reason_for,receipt
                passage=host.corpus.passages[investigation_plan['selected']['passage']]
                require(knowledge.step(k,host.corpus,selection=(passage,reason_for(investigation_plan))),
                        'investigation knowledge progress mismatch')
                event['investigation']=receipt(investigation_plan,k)
            elif challenge_plan is not None:
                from .evidence_challenge import reason_for,receipt
                passage=host.corpus.passages[challenge_plan['selected']['passage']]
                require(knowledge.step(k,host.corpus,selection=(passage,reason_for(challenge_plan))),
                        'challenge knowledge progress mismatch')
                event['challenge']=receipt(challenge_plan,k)
            elif inquiry_plan is None:
                require(knowledge.step(k,host.corpus),'knowledge progress mismatch')
            else:
                from .targeted_inquiry import reason_for,receipt
                passage=host.corpus.passages[inquiry_plan['selected']['passage']]
                require(knowledge.step(k,host.corpus,selection=(passage,reason_for(inquiry_plan))),
                        'inquiry knowledge progress mismatch')
                event['inquiry']=receipt(inquiry_plan,k)
            gain=len(k['evidence'])-prior;event['after']=fingerprint(k)
            event['detail']=dict(passage=k['trace'][-1]['passage'],outcome=k['trace'][-1]['outcome'])
        elif lane=='expansion':
            e=s['expansion'];prior=len(e['library']);event['before']=fingerprint(e)
            require(expansion.step(e,host.curriculum),'expansion progress mismatch')
            gain=len(e['library'])-prior;event['after']=fingerprint(e)
            event['detail']=dict(round=e['round'],promotion=e['trace'][-1]['decision'],
                                 library_anchor=fingerprint(e['library']))
        elif lane=='research':
            event['before']=fingerprint(s['research'])
            if s['research'] is None:
                # Dependency is explicit and immutable: ASC starts only after all
                # expansion gates complete, with that validated library pinned.
                s['research']=asc.new_state(host.world,per_source=s['per_source'],
                    internal_limit=s['internal_limit'],capabilities=s['expansion']['library'])
                event['handoff']=dict(source='expansion',library_anchor=s['research']['capability_anchor'])
            r=s['research'];prior=sum(v['discovery'] is not None for v in r['sources'].values())
            changed=asc.step(r,host.world)
            gain=sum(v['discovery'] is not None for v in r['sources'].values())-prior
            event['after']=fingerprint(r)
            event['detail']=dict(step=r['step'],status=r['status'],
                                 subject=r['trace'][-1]['source'] if changed else None)
        else:
            if planned is not None:
                m=s['missions'][planned['next_mission']]
                require(m['status']=='pending' and ready(s,m),'executive target unavailable')
            else:
                m=next(m for m in pending(s) if ready(s,m))
            if regulated is not None:require(m['request']['id']==regulated['selected'],'regulation target mismatch')
            event['before']=fingerprint(m)
            event['detail']=run_mission(s,m,memo)
            event['after']=fingerprint(m)
            gain=1 # Completion, NOT a correctness reward.
    after=memo.stats()
    delta={k:after[k]-before[k] for k in COUNTERS}
    for k,v in delta.items():s['compute'][k]+=v
    event['compute']=delta
    event['progress']=gain
    s.update(frame.advance(lane,gain))
    s['actions']+=1;s['trace'].append(event)
    return True


def summary(s):
    return dict(policy=s['policy'],actions=s['actions'],imports=s['imports'],status='ready' if eligible(s) else 'resting',
                eligible=eligible(s),lane_counts=dict(Counter(t['lane'] for t in s['trace'])),
                knowledge=knowledge.summary(s['knowledge']),expansion=expansion.status(s['expansion']),
                research=asc.summary(s['research']) if s['research'] is not None else None,
                research_limit=s['research_limit'],research_library_anchor=s['research'].get('capability_anchor')
                if s['research'] is not None else None,
                missions={k:{'status':m['status'],'result_status':m['result']['status'] if m['result'] is not None else None,
                             'completed_at':m.get('completed_at')} for k,m in s['missions'].items()},
                compute=dict(s['compute']),anchor=fingerprint(s))
