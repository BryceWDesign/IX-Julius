"""Persistent, explicitly authorized neural skill acquisition and retention."""
import re
from copy import deepcopy
from .core import canonical,fingerprint,require
from .population import CAPACITY,DEFAULT_GROUPS,Head,learn,predict,settings
from .neural_plasticity import (Resident,dependencies,pack_unit,load_unit,validate_unit,
                                update,forward,group_sizes,EPOCHS)

FORMAT='julius-lifelong-v1'
MAX_MISSIONS=16
MAX_SKILLS=12
MAX_ROWS=128
TOL=1e-10


def clean(raw):
    from run_population import validate
    require({'id','kind','skill','request'}<=set(raw)<={'id','kind','skill','request','size','groups'},
            'lifelong mission fields')
    require(raw['kind']=='lifelong' and type(raw['skill']) is str and
            re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}',raw['skill']), 'lifelong skill')
    size=raw.get('size',CAPACITY);groups=raw.get('groups',DEFAULT_GROUPS)
    settings(size,groups,'recruit')
    train,_,_,_=validate(raw['request'])
    require(len(train)>=8,'lifelong requires at least eight training rows')
    return dict(id=raw['id'],kind='lifelong',skill=raw['skill'],request=raw['request'],size=size,groups=groups)


def empty(size):
    return dict(format=FORMAT,size=size,weights={},skills={},revision=0)


def head_dict(head):
    return dict(entries=[[j,w] for j,w in head.entries],consistent=head.consistent)


def head_load(size,row):
    from math import isfinite
    require(type(row) is dict and set(row)=={'entries','consistent'} and
            type(row['consistent']) is bool and type(row['entries']) is list and len(row['entries'])<=16,
            'lifelong head shape')
    entries=[]
    for p in row['entries']:
        require(type(p) is list and len(p)==2 and type(p[0]) is int and 0<=p[0]<=size and
                type(p[1]) in (float,int) and isfinite(p[1]) and abs(p[1])<=4.,'lifelong head weight')
        entries.append(tuple(p))
    require(len({j for j,w in entries})==len(entries),'duplicate head weight')
    return Head(size,tuple(entries),row['consistent'])


def merge_rows(a,b):
    data={}
    for x,y in list(a)+list(b):
        key=tuple(x)
        require(key not in data or data[key]==y,'contradictory labels for named skill')
        data[key]=y
    return [[list(x),y] for x,y in data.items()]


def partition(request,prior):
    """Current held-in validation is never used to fit; prior guard rows stay held out."""
    rows=request['request']['train'];split=len(rows)-max(2,len(rows)//4)
    prior_fit=prior['fit'] if prior else []
    prior_guard=prior['guard'] if prior else []
    all_known=merge_rows(prior_fit+prior_guard,rows)
    require(len(all_known)<=MAX_ROWS,'lifelong skill observation capacity')
    guard_keys={tuple(x) for x,_ in prior_guard}
    fit_keys={tuple(x) for x,_ in prior_fit}
    # Novel validation rows cannot have been seen in either prior role.
    fresh_guard=[r for r in rows[split:] if tuple(r[0]) not in fit_keys|guard_keys]
    guard=merge_rows(prior_guard,fresh_guard)
    held={tuple(x) for x,_ in guard}
    current_fit=[r for r in rows[:split] if tuple(r[0]) not in held]
    fit=merge_rows(prior_fit,current_fit)
    # Bound training per action; latest rows prioritized; full retained labeled
    # observations remain in the guard against forgetting.
    training=merge_rows(prior_fit,current_fit)[-40:]
    return fit,guard,training,fresh_guard


def metrics(net,head,rows,domain):
    old=net.numeric;net.numeric=domain=='numbers'
    try:
        scores,_=predict(net,head,[x for x,_ in rows])
    finally:net.numeric=old
    return dict(wrong=sum((p==.5 or int(p>=.5)!=y) for p,(_,y) in zip(scores,rows,strict=True)),
                mse=sum((p-y)**2 for p,(_,y) in zip(scores,rows,strict=True))/len(rows) if rows else 0.,
                rows=len(rows))


def safe(after,before):
    return after['wrong']<=before['wrong'] and after['mse']<=before['mse']+TOL


def better(after,before):
    return safe(after,before) and after['mse']<before['mse']-1e-7


def retention(net,memory,skill,head=None):
    result={}
    for name,s in memory['skills'].items():
        h=head if name==skill and head is not None else head_load(memory['size'],s['head'])
        result[name]=metrics(net,h,s['fit']+s['guard'],s['domain'])
    return result


def bounded_head(head):
    return Head(head.width,tuple((j,min(4.,max(-4.,w))) for j,w in head.entries),head.consistent)


def evolve(memory,request,resident=None):
    """Run a candidate transaction: return a detached memory and frozen evidence.

    No audit/pool/target label participates in fitting or model selection.
    The initial fresh head, equal-compute head-only arm, and plastic arm all
    start from the same retained representation/selected reference.
    """
    from run_population import validate
    q=request['request'];skill=request['skill'];domain=q['domain']
    train,audit,pool,targets=validate(q)
    prior=memory['skills'].get(skill)
    require(memory['size']==request['size'],'lifelong bank size immutable')
    require(prior is not None or len(memory['skills'])<MAX_SKILLS,'lifelong skill capacity')
    require(prior is None or prior['domain']==domain,'lifelong skill domain immutable')
    fit,guard,training,fresh_guard=partition(request,prior)
    require(training,'no fitting rows')
    resident=resident or Resident()
    net=resident.get(memory,domain)
    # Prior head predictions are frozen before new fitting, as a transfer diagnostic.
    inputs=[x for x,_ in audit+pool]+targets
    old_head=head_load(memory['size'],prior['head']) if prior else None
    pre_scores=predict(net,old_head,inputs)[0] if old_head else None
    # Use a shared bank for new task and a prior head for repeated skills when
    # its training loss is lower. Recruitment only sees authorized fit rows.
    if not fresh_guard:
        require(old_head is not None,'new skill requires novel validation')
        reference=old_head;origin='retained'
        selection=dict(strategy='retained-no-new-validation',screened_units=0,screened_unit_examples=0)
    else:
        fresh,selection=learn(net,training,request['groups'],'recruit')
        fresh=bounded_head(fresh)
        reference=fresh;origin='recruited'
        if old_head is not None and metrics(net,old_head,training,domain)['mse']<=metrics(net,fresh,training,domain)['mse']:
            reference=old_head;origin='retained'
    reference=Head(reference.width,reference.entries,all(abs(forward(net,reference.weights,x)[0]-(2*y-1))<.75 for x,y in training))
    _,needed=dependencies(net,reference.weights)
    original={j:pack_unit(net.units[j]) for j in sorted(needed)}
    checks_before=retention(net,memory,skill)
    reference_predictions=predict(net,reference,inputs)[0]
    head_only_predictions=plastic_predictions=None
    ref_score=metrics(net,reference,fresh_guard,domain)
    ref_retain=retention(net,memory,skill,reference)
    def retain_ok(checks):return all(safe(checks[n],before) for n,before in checks_before.items())
    # Reference must not degrade a previously consolidated skill.
    # With no fresh validation, no new head or plastic change can be committed.
    chosen=reference if fresh_guard and retain_ok(ref_retain) else old_head
    selected='reference' if chosen is reference else 'retained' if chosen is not None else 'withheld'
    if not fresh_guard:selected='retained' if old_head is not None else 'withheld'
    head_scores=plastic_scores=None;head_retain=plastic_retain=None
    candidate_patch={};head_only=None;plastic=None
    try:
        if fresh_guard:
            head_only=update(net,reference,training,plastic=False)
            head_only_predictions=predict(net,head_only,inputs)[0]
            head_scores=metrics(net,head_only,fresh_guard,domain)
            head_retain=retention(net,memory,skill,head_only)
            if retain_ok(head_retain) and better(head_scores,ref_score):
                chosen=head_only;selected='head-only'
            best_score=head_scores if selected=='head-only' else ref_score
            plastic=update(net,reference,training,plastic=True)
            plastic_predictions=predict(net,plastic,inputs)[0]
            plastic_scores=metrics(net,plastic,fresh_guard,domain)
            plastic_retain=retention(net,memory,skill,plastic)
            candidate_patch={str(j):pack_unit(net.units[j]) for j,old in original.items()
                             if pack_unit(net.units[j])!=old}
            # Strict improvement over reference AND safe equal-compute control
            # if the latter can pass retention. No guard reuse for SGD.
            if candidate_patch and retain_ok(plastic_retain) and better(plastic_scores,best_score):
                chosen=plastic;selected='plastic'
        if selected!='plastic':
            for j,old in original.items():load_unit(net.units[j],old)
        patch=candidate_patch if selected=='plastic' else {}
        new=deepcopy(memory)
        if selected in ('reference','head-only','plastic'):
            new['skills'][skill]=dict(domain=domain,head=head_dict(chosen),fit=fit,guard=guard)
            new['weights'].update(patch)
            new['revision']+=1
        elif prior is not None:
            chosen=old_head
        # If no accepted head, neutral scores cannot fill a target.
        if chosen is None:
            scores=[.5]*len(inputs);execution=dict(groups=0,encoders=0,outputs=0,batch_hits=0)
        else:
            scores,execution=predict(net,chosen,inputs)
        encoder_changes=sum(p[0]!=original[int(j)][0] or p[1]!=original[int(j)][1] for j,p in patch.items())
        spline_changes=sum(p[2]!=original[int(j)][2] for j,p in patch.items())
        info=dict(format=FORMAT,skill=skill,domain=domain,population=memory['size'],groups=len(net.groups),
                  before_anchor=fingerprint(memory),after_anchor=fingerprint(new),
                  selection=selected,reference_origin=origin,recruitment=selection,
                  head=head_dict(chosen) if chosen is not None else None,
                  training_rows=len(training),fresh_validation_rows=len(fresh_guard),
                  epochs=EPOCHS,reference_validation=ref_score,head_only_validation=head_scores,
                  plastic_validation=plastic_scores,retention_before=checks_before,
                  retention_reference=ref_retain,retention_head_only=head_retain,
                  retention_plastic=plastic_retain,patch=patch,
                  attempted_changed_units=len(candidate_patch),changed_encoder_units=encoder_changes,
                  changed_spline_units=spline_changes,skill_after=new['skills'].get(skill),
                  pre_fit_scores=pre_scores,reference_scores=reference_predictions,
                  head_only_scores=head_only_predictions,plastic_scores=plastic_predictions,model=dict(training_consistent=bool(chosen and chosen.consistent and
                      all(abs(forward(net,chosen.weights,x)[0]-(2*y-1))<.75 for x,y in training))),
                  execution=execution,scores=scores,input_anchor=fingerprint(inputs))
        info['freeze_anchor']=fingerprint(info)
        resident.commit(new)
        return new,info
    except BaseException:
        resident.invalidate()
        raise


def check_queue(requests):
    """Validate the bank identity/capacity for all queued missions atomically."""
    missions=[r for r in requests if r['kind']=='lifelong']
    require(len(missions)<=MAX_MISSIONS,'lifelong mission capacity')
    require(len({r['size'] for r in missions})<=1,'lifelong bank size immutable')
    skills={}
    for r in missions:
        q=r['request'];name=r['skill']
        domain,rows=skills.get(name,(q['domain'],[]))
        require(domain==q['domain'],'lifelong skill domain immutable')
        rows=merge_rows(rows,q['train'])
        require(len(rows)<=MAX_ROWS,'lifelong skill observation capacity')
        skills[name]=domain,rows
    require(len(skills)<=MAX_SKILLS,'lifelong skill capacity')


def evaluate(memory,request,resident=None):
    from run_population import admission
    from .bundled import infer,MANIFEST_SHA256
    from .unified import prediction_status
    if memory is None:memory=empty(request['size'])
    new,evidence=evolve(memory,request,resident)
    baseline=infer(request['request'])
    gate=admission(request['request'],evidence,baseline)
    r=dict(status=prediction_status([d['experimental'] for d in gate['decisions']]),
           format=FORMAT,evidence=evidence,baseline=baseline,**gate)
    r['receipt_anchor']=fingerprint(r)
    return MANIFEST_SHA256,r,new


def apply_receipt(memory,request,result):
    """Rebuild exact durable overlay and skill ledger without running fitting."""
    from run_population import admission
    from .unified import prediction_status
    r=result;e=r['evidence'];q=request['request'];skill=request['skill']
    require(r['format']==FORMAT and e['format']==FORMAT and
            r['receipt_anchor']==fingerprint({k:v for k,v in r.items() if k!='receipt_anchor'}),
            'lifelong receipt anchor')
    require(e['freeze_anchor']==fingerprint({k:v for k,v in e.items() if k!='freeze_anchor'}) and
            e['before_anchor']==fingerprint(memory) and e['population']==request['size']==memory['size'] and
            e['skill']==skill and e['domain']==q['domain'] and
            e['groups']==len(list(group_sizes(memory['size']))) and
            e['input_anchor']==fingerprint([x for x,y in q['audit']+q['pool']]+q['targets']),
            'lifelong evidence binding')
    prior=memory['skills'].get(skill)
    fit,guard,training,fresh_guard=partition(request,prior)
    require(e['training_rows']==len(training) and e['fresh_validation_rows']==len(fresh_guard)
            and e['epochs']==EPOCHS,'lifelong partition binding')
    selected=e['selection'];patch=e['patch']
    require(selected in ('plastic','head-only','reference','retained','withheld') and type(patch) is dict and
            len(patch)<=144 and (bool(patch)==(selected=='plastic')),'plastic patch admission')
    require(type(e['changed_encoder_units']) is int and type(e['changed_spline_units']) is int and
            0<=e['changed_encoder_units']<=len(patch) and 0<=e['changed_spline_units']<=len(patch) and
            e['attempted_changed_units']>=len(patch),'plastic parameter counter')
    if selected in ('plastic','head-only','reference'):
        require(fresh_guard and e['head'] is not None,'lifelong validation required')
        before=e['retention_before']
        require(set(before)==set(memory['skills']),'lifelong retention inventory')
        key={'plastic':'retention_plastic','head-only':'retention_head_only','reference':'retention_reference'}[selected]
        checks=e[key]
        require(set(checks)==set(before) and all(safe(checks[n],before[n]) for n in before),
                'lifelong retention regression')
        if selected=='head-only':
            require(better(e['head_only_validation'],e['reference_validation']),'head-only validation regression')
        if selected=='plastic':
            ref=e['reference_validation'];h=e['head_only_validation']
            if set(e['retention_head_only'])==set(before) and all(safe(e['retention_head_only'][n],before[n]) for n in before) and better(h,ref):ref=h
            require(better(e['plastic_validation'],ref),'plastic validation regression')
        head_load(memory['size'],e['head'])
        expected=dict(domain=q['domain'],head=e['head'],fit=fit,guard=guard)
        require(e['skill_after']==expected,'lifelong skill binding')
        new=deepcopy(memory)
        new['skills'][skill]=expected
        for j,row in patch.items():
            require(type(j) is str and j.isdecimal() and str(int(j))==j,'plastic unit key')
            validate_unit(memory['size'],int(j),row)
            new['weights'][j]=row
        new['revision']+=1
    else:
        require(e['skill_after']==prior and e['head']==(prior['head'] if prior else None)
                and selected==('retained' if prior is not None else 'withheld'),'lifelong rejection drift')
        new=memory
    expected_scores={'plastic':e['plastic_scores'],'head-only':e['head_only_scores'],
                     'reference':e['reference_scores'],'retained':e['pre_fit_scores'],
                     'withheld':[.5]*(len(q['audit'])+len(q['pool'])+len(q['targets']))}[selected]
    require(e['scores']==expected_scores,'lifelong frozen selected scores')
    require(e['after_anchor']==fingerprint(new),'lifelong state continuity')
    require(type(e['model']['training_consistent']) is bool and
            (not e['model']['training_consistent'] or bool(e['head'] and e['head']['consistent'])),
            'lifelong model binding')
    expected=admission(q,e,r['baseline'])
    require(all(canonical(r[k])==canonical(v) for k,v in expected.items()) and
            r['status']==prediction_status([d['experimental'] for d in r['decisions']]),'lifelong gate drift')
    return new


def verify(state):
    from .bundled import MANIFEST_SHA256
    missions=[m for m in state['missions'].values() if m['request']['kind']=='lifelong']
    check_queue([m['request'] for m in missions])
    for m in missions:
        require(canonical(clean(m['request']))==canonical(m['request']),'lifelong request drift')
    complete=sorted((m for m in missions if m['status']=='complete'),key=lambda m:m['completed_at'])
    memory=None
    for m in complete:
        require(m['source_anchor']==MANIFEST_SHA256,'lifelong source anchor')
        if memory is None:memory=empty(m['request']['size'])
        memory=apply_receipt(memory,m['request'],m['result'])
    require(state.get('neural_memory')==memory,'lifelong checkpoint memory mismatch')
    return True


def audit(state):
    """Full read-only chronological re-execution, including bundled engines."""
    verify(state)
    complete=sorted((m for m in state['missions'].values() if m['request']['kind']=='lifelong'
                     and m['status']=='complete'),key=lambda m:m['completed_at'])
    memory=None;resident=Resident();rows=[]
    for m in complete:
        src,r,memory=evaluate(memory,m['request'],resident)
        require(src==m['source_anchor'] and canonical(r)==canonical(m['result']),'lifelong full replay mismatch')
        rows.append(dict(id=m['request']['id'],receipt=m['receipt'],verified=True))
    require(memory==state.get('neural_memory'),'lifelong full state replay mismatch')
    return dict(verified=len(rows),missions=rows,bank_builds=resident.builds,
                memory_anchor=fingerprint(memory),checkpoint_anchor=fingerprint(state))


def history(state):
    memory=state.get('neural_memory')
    rows=[]
    for m in sorted(state['missions'].values(),key=lambda m:m['sequence']):
        q=m['request']
        if q['kind']!='lifelong':continue
        row=dict(id=q['id'],skill=q['skill'],status=m['status'],population=q['size'])
        if m['status']=='complete':
            e=m['result']['evidence']
            row.update(selection=e['selection'],changed_encoder_units=e['changed_encoder_units'],
                       changed_spline_units=e['changed_spline_units'],receipt=m['receipt'],
                       memory_anchor=e['after_anchor'],result_status=m['result']['status'])
        rows.append(row)
    return dict(population=memory['size'] if memory else None,revision=memory['revision'] if memory else 0,
                adapted_units=len(memory['weights']) if memory else 0,
                skills=sorted(memory['skills']) if memory else [],memory_anchor=fingerprint(memory),
                capacity=MAX_MISSIONS,rows=rows)


def recall(state,skill,inputs):
    """Read-only prediction from a retained head; no labels or admission claim."""
    memory=state.get('neural_memory')
    require(memory is not None and skill in memory['skills'],'unknown retained neural skill')
    require(type(inputs) is list and 1<=len(inputs)<=32 and all(type(x) is list for x in inputs),
            'lifelong recall input bound')
    s=memory['skills'][skill];net=Resident().get(memory,s['domain'])
    rows=[list(x) for x in inputs]
    for x in rows:net.vector(x)
    scores,execution=predict(net,head_load(memory['size'],s['head']),rows)
    return dict(skill=skill,domain=s['domain'],population=memory['size'],memory_anchor=fingerprint(memory),
                scores=[dict(input=x,score=p,exploratory_prediction=int(p>=.5) if abs(p-.5)>=.1 else None)
                        for x,p in zip(rows,scores,strict=True)],
                execution=execution,authority='unverified_recall_only')
