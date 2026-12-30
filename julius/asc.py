"""GENESIS spontaneous research: self-generated questions and bounded topic expansion."""
from collections import Counter
from random import Random
from .core import canonical, fingerprint, require, ContractError
from .asc_models import fit, output, evaluate, select_candidate, distance, freeze, strategy
from .asc_world import points, composition, MAX_INTERNAL, PROPERTIES, property_points, property_sample

MODES=('active','random','scheduled')
MAX_STEPS=1024


def new_state(host,mode='active',per_source=10,internal_limit=8,seed=1,capabilities=None):
    require(mode in MODES and type(per_source) is int and 1<=per_source<=32,'query policy')
    require(type(internal_limit) is int and 0<=internal_limit<=MAX_INTERNAL,'topic limit')
    require(type(seed) is int and 0<=seed<2**32,'seed')
    result={'schema':1,'dataset':host.identity,'external':host.identities,'mode':mode,
            'per_source':per_source,'internal_limit':internal_limit,'seed':seed,
            'step':0,'sources':host.initial(),'trace':[],'attempts':[],
            'extensions':[],'status':'ready'}
    if capabilities is not None:
        from .expansion_programs import validate_library
        library=validate_library(capabilities)
        result['capabilities']=library
        result['capability_anchor']=fingerprint(library)
        for record in result['sources'].values():
            record['capabilities']=library
    return result


def extend(state,host):
    """Only explicit, append-only authorization. Existing observations cannot change."""
    require(state['external'].keys()<host.identities.keys()
            and all(host.identities[k]==v for k,v in state['external'].items()),'corpus is not an append-only extension')
    additions=sorted(host.identities.keys()-state['external'].keys())
    for name in additions:
        require(name not in state['sources'],'source collision')
        state['sources'][name]=host.public(name)
        if 'capabilities' in state:state['sources'][name]['capabilities']=state['capabilities']
    state['extensions'].append({'previous':state['dataset'],'next':host.identity,
                                'added':additions,'at_step':state['step']})
    state['dataset']=host.identity
    state['external']=host.identities
    state['status']='paused'


def choose(state):
    """Find the best unresolved contrast across all current research subjects."""
    options=[]
    for name,r in sorted(state['sources'].items()):
        if r['closed']:
            continue
        models=fit(r)
        # More labels cannot restore an exact fixed numeric/grid version space.
        # A concept model can gain repeated support later; keep exploring those.
        if not models and r['kind']!='concept' and not (r['kind']=='numeric' and r['schema']==[1] and len(r['rows'])<6):
            options.append((1.1,name,None,{'answer':None,'confidence':0.,'disagreement':1.,'alternatives':0},0))
            continue
        for x in r['allowed']:
            p=output(r,models,x)
            novel=min(distance(r['kind'],x,old) for old,_ in r['rows'])
            # Model disagreement plus novelty / falsification; reduce starvation.
            score=(.8*p['disagreement']+.2*novel)/(1+.12*r['queries'])
            options.append((score,name,x,p,len(models)))
    if not options:
        return None
    if state['mode']=='random':
        return Random(state['seed']+state['step']).choice(options)
    if state['mode']=='scheduled':
        return min(options,key=lambda q:(state['sources'][q[1]]['queries'],q[1],canonical(q[2])))
    return min(options,key=lambda q:(-q[0],q[1],canonical(q[2])))


def build_origin(state, outer_name, inner_name):
    a,b=(state['sources'][k] for k in (outer_name,inner_name))
    if not a['discovery'] or not b['discovery'] or a['kind']!=b['kind'] or a['kind']=='concept':
        return None
    if a['kind']=='numeric' and (a['schema']!=[1] or b['schema']!=[1]):
        return None
    depth=max(a['depth'],b['depth'])+1
    if depth>3:
        return None
    outer,inner=a['discovery']['program'],b['discovery']['program']
    base={'type':'composition','kind':a['kind'],'outer':outer,'inner':inner,'parents':[outer_name,inner_name],'depth':depth}
    return dict(base,seed=int(fingerprint([state['seed'],base])[:12],16))


def novelty(state,origin):
    """Empirically distinguish a composition from known parent/child behavior."""
    kind=origin['kind']
    probes=points(kind,17041,12)
    try:
        target=tuple(canonical(composition(kind,origin['outer'],origin['inner'],x)) for x in probes)
        for name,r in sorted(state['sources'].items()):
            # Compare every validated comparable model; also compare unlearned internal oracles.
            if r['kind']!=kind or (kind=='numeric' and r['schema']!=[1]):
                continue
            if r['discovery']:
                old=tuple(canonical(evaluate(kind,r['discovery']['program'],x)) for x in probes)
                if old==target:
                    return False
            if r['origin']:
                old=tuple(canonical(composition(kind,r['origin']['outer'],r['origin']['inner'],x)) for x in probes)
                if old==target:
                    return False
        return True
    except (ValueError,IndexError,OverflowError):
        return False


def property_origins(state,latest):
    r=state['sources'][latest]
    if r['kind'] not in PROPERTIES or not r['discovery'] or r['depth']>=3:
        return []
    kind=r['kind'];arity=r['schema'][0] if kind=='numeric' else 0
    program=r['discovery']['program'];ranked=[]
    for prop in PROPERTIES[kind]:
        # Rank only using independently generated MODEL-relative observations.
        rows=[row for x in property_points(kind,arity,8107,32)
              if (row:=property_sample(kind,program,prop,x)) is not None]
        counts=Counter(y for _,y in rows)
        if len(counts)<2:
            continue
        mass=sum(counts.values())
        diversity=1-sum((v/mass)**2 for v in counts.values())
        base={'type':'property','kind':'concept','parent_kind':kind,'arity':arity,
              'program':program,'property':prop,'parents':[latest],'depth':r['depth']+1}
        ranked.append((diversity,dict(base,seed=int(fingerprint([state['seed'],base])[:12],16))))
    return [v for _,v in sorted(ranked,key=lambda entry:(-entry[0],entry[1]['property']))]


def expand(state,host,latest):
    """Create a genuinely new, model-derived research subject, not a scripted task list.

    The candidate oracle is a composition of two independently audited learned
    representations. Each child is a model-relative simulation, not new world data.
    """
    if sum(r['origin'] is not None for r in state['sources'].values())>=state['internal_limit']:
        return None
    discovered=[name for name,r in sorted(state['sources'].items()) if r['discovery']]
    pairs=[]
    for donor in discovered:
        pairs.extend(((latest,donor),(donor,latest)))
    # Prefer shallow, distinct parent models before self-composition; deterministic.
    pairs=sorted(set(pairs),key=lambda pair:(max(state['sources'][n]['depth'] for n in pair),
                                            pair[0]==pair[1],pair))
    compositions=[origin for a,b in pairs if (origin:=build_origin(state,a,b)) is not None]
    properties=property_origins(state,latest)
    counts=Counter(r['origin']['type'] for r in state['sources'].values() if r['origin'])
    proposals=(properties+compositions if counts['property']<counts['composition'] else compositions+properties)
    for origin in proposals:
        if origin['type']=='property':
            # Distinct parent names alone are not evidence of a new concept.
            comparison=('parent_kind','arity','property')
            kind=origin['parent_kind'];arity=origin['arity'];prop=origin['property']
            probes=property_points(kind,arity,41931,12)
            def labels(o):
                return tuple(row[1] if (row:=property_sample(kind,o['program'],prop,x)) else None
                             for x in probes)
            if any(r['origin'] and r['origin']['type']=='property' and
                   all(r['origin'][k]==origin[k] for k in comparison) and
                   labels(r['origin'])==labels(origin) for r in state['sources'].values()):
                continue
        key=fingerprint(origin)
        if key in state['attempts']:
            continue
        state['attempts'].append(key)
        if origin['type']=='composition' and not novelty(state,origin):
            continue
        name='self-'+key[:24]
        try:
            r=host.public(name,origin)
        except ContractError:
            # Candidate generated outside the bounded laboratory (e.g. overflow).
            continue
        if origin['type']=='composition':
            a,b=origin['parents']
            r['question']='What rule describes applying '+a+' after '+b+'?'
        else:
            r['question']='Which input properties predict '+origin['property']+' for the learned model '+origin['parents'][0]+'?'
        if 'capabilities' in state:r['capabilities']=state['capabilities']
        state['sources'][name]=r
        return {'name':name,'kind':r['kind'],'question':r['question'],
                'parents':origin['parents'],'depth':origin['depth'],'research_type':origin['type'],'model_relative':True}
    return None


def step(state,host):
    require(state['dataset']==host.identity and state['step']<MAX_STEPS,'scope or budget')
    selected=choose(state)
    if selected is None:
        state['status']='resting';return False
    priority,name,x,p,n=selected
    r=state['sources'][name]
    before=fit(r)
    if x is None:
        r['closed']=True
        r['resolution']='representation_exhausted'
        state['step']+=1
        state['trace'].append({'step':state['step'],'source':name,'kind':r['kind'],
                               'internal':r['origin'] is not None,'action':'retire_unresolved',
                               'question':'Can any available representation explain '+name+'?',
                               'reason':'No consistent arithmetic/grid representation or supported fallback; new labels cannot restore eliminated fixed programs.',
                               'refuted':0,'mode':'reflective'})
        state['status']='resting' if all(q['closed'] for q in state['sources'].values()) else 'paused'
        return True
    y=host.observe(name,r['origin'],x)
    r['rows'].append([x,y]);r['allowed'].remove(x);r['queries']+=1
    after=fit(r)
    event={'step':state['step']+1,'source':name,'kind':r['kind'],'internal':r['origin'] is not None,
           'question':'What output does '+name+' produce for '+canonical(x).decode()+'?',
           'input':x,'prediction_before':p,'observed':y,'priority':priority,
           'candidate_count_before':n,'candidate_count_after':len(after),
           'action':'probe','representation_before':strategy(r,before),'representation_after':strategy(r,after),
           'refuted':sum(canonical(pred)!=canonical(y) for model in before
                         if (pred:=evaluate(r['kind'],model,x)) is not None),
           'mode':'investigative' if p['disagreement']>.15 else 'deliberative'}
    if r['queries']>=state['per_source'] or not r['allowed']:
        r['closed']=True
        r['resolution']='observation_budget'
        candidate=select_candidate(r,after)
        review=host.audit(name,r,candidate)
        event['review']=review
        if review['accepted']:
            r['discovery']={'program':candidate,'audit':review,'at_step':event['step']}
            if state['mode']=='active':
                created=expand(state,host,name)
                if created:
                    event['new_topic']=created
    state['step']+=1
    state['trace'].append(event)
    state['status']='resting' if all(r['closed'] for r in state['sources'].values()) else 'paused'
    return True


def summary(state):
    phases=Counter(e['mode'] for e in state['trace'])
    kinds=Counter(r['kind'] for r in state['sources'].values())
    result={'status':state['status'],'mode':state['mode'],'steps':state['step'],
            'source_types':dict(kinds),'external_subjects':len(state['external']),
            'self_generated_subjects':sum(r['origin'] is not None for r in state['sources'].values()),
            'closed_subjects':sum(r['closed'] for r in state['sources'].values()),
            'validated_world_hypotheses':sum(r['discovery'] is not None and r['origin'] is None for r in state['sources'].values()),
            'validated_simulation_hypotheses':sum(r['discovery'] is not None and r['origin'] is not None for r in state['sources'].values()),
            'rejected_hypotheses':sum(e.get('review',{}).get('checked',0)>0 and not e['review']['accepted'] for e in state['trace']),
            'unresolved_reviews':sum('review' in e and not e['review'].get('checked',0) for e in state['trace']),
            'refuted_candidates':sum(e['refuted'] for e in state['trace']),
            'external_probes':sum(not e['internal'] and e['action']=='probe' for e in state['trace']),
            'internal_probes':sum(e['internal'] and e['action']=='probe' for e in state['trace']),
            'retired_unresolved':sum(e['action']=='retire_unresolved' for e in state['trace']),
            'representation_switches':sum(e.get('representation_before')!=e.get('representation_after') for e in state['trace'] if e['action']=='probe'),
            'polynomial_discoveries':sum(r['discovery'] is not None and r['kind']=='numeric' and r['discovery']['program'][0]=='poly' for r in state['sources'].values()),
            'topic_switches':sum(a['source']!=b['source'] for a,b in zip(state['trace'],state['trace'][1:])),
            'cognitive_modes':dict(phases),'attempted_topic_proposals':len(state['attempts']),
            'corpus_extensions':len(state['extensions']),
            'self_generated_compositions':sum(r['origin'] is not None and r['origin']['type']=='composition' for r in state['sources'].values()),
            'self_generated_property_inquiries':sum(r['origin'] is not None and r['origin']['type']=='property' for r in state['sources'].values()),
            'validation_labels':sum(e.get('review',{}).get('checked',0) for e in state['trace']),
            'anchor':fingerprint(state)}
    if 'capabilities' in state:
        result['retained_capabilities']=len(state['capabilities'])
        result['capability_anchor']=state['capability_anchor']
    return result
