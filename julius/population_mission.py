"""Typed, explicitly queued neural tasks in the existing transactional workspace."""
from .core import canonical,fingerprint,require
from .population import CAPACITY,DEFAULT_GROUPS,settings

MAX_MISSIONS = 8


def clean(raw):
    from run_population import validate
    require({'id','kind','request'}<=set(raw)<={'id','kind','request','size','groups','strategy'},
            'population mission fields')
    require(raw['kind']=='population','population mission kind')
    size=raw.get('size',CAPACITY)
    groups=raw.get('groups',DEFAULT_GROUPS)
    strategy=raw.get('strategy','recruit')
    settings(size,groups,strategy)
    validate(raw['request'])
    return dict(id=raw['id'],kind='population',request=raw['request'],
                size=size,groups=groups,strategy=strategy)


def evaluate(request):
    from run_population import run
    from .unified import prediction_status
    from .bundled import MANIFEST_SHA256
    result=run(request['request'],request['size'],request['groups'],request['strategy'])
    return MANIFEST_SHA256,dict(status=prediction_status([d['experimental'] for d in result['decisions']]),**result)


def verify_mission(m):
    """Cheap structural commitment/admission replay; no model fitting during load."""
    from run_population import admission
    from .unified import prediction_status
    from .bundled import MANIFEST_SHA256
    request=m['request']
    if request['kind']!='population':return
    require(canonical(clean(request))==canonical(request),'population request drift')
    if m['status']=='pending':return
    r=m['result']
    require(m['source_anchor']==MANIFEST_SHA256 and r['format']=='julius-population-v1' and
            r['request_anchor']==fingerprint(request['request']), 'population source/request binding')
    require(r['receipt_anchor']==fingerprint({k:v for k,v in r.items() if k not in ('status','receipt_anchor')}),
            'population receipt anchor')
    evidence={k:r[k] for k in ('model','execution','scores','input_anchor','freeze_anchor')}
    model=r['model']
    require(model['model_anchor']==fingerprint({k:v for k,v in model.items() if k!='model_anchor'}) and
            r['freeze_anchor']==fingerprint({k:v for k,v in evidence.items() if k!='freeze_anchor'}),
            'population model/freeze anchor')
    q=request['request']
    require(model['population']==request['size'] and model['strategy']==request['strategy'] and
            model['group_budget']==(None if request['strategy']=='full' else request['groups']) and
            model['training_anchor']==fingerprint(q['train']) and model['domain']==q['domain'] and
            r['input_anchor']==fingerprint([x for x,_ in q['audit']+q['pool']]+q['targets']),
            'population configuration binding')
    expected=admission(q,evidence,r['baseline'])
    require(all(canonical(r[k])==canonical(v) for k,v in expected.items()) and
            r['status']==prediction_status([d['experimental'] for d in r['decisions']]),
            'population admission drift')


def verify(state):
    population=[m for m in state['missions'].values() if m['request']['kind']=='population']
    require(len(population)<=MAX_MISSIONS,'population mission capacity')
    for m in population:verify_mission(m)


def audit(state,name):
    """Explicit read-only full native model and parent re-execution."""
    require(name in state['missions'],'unknown population mission')
    m=state['missions'][name]
    require(m['request']['kind']=='population' and m['status']=='complete','completed population mission required')
    verify_mission(m)
    source,result=evaluate(m['request'])
    require(source==m['source_anchor'] and canonical(result)==canonical(m['result']),
            'population full replay mismatch')
    return dict(id=name,verified=True,receipt=m['receipt'],checkpoint_anchor=fingerprint(state),
                model_anchor=result['model']['model_anchor'],population=result['model']['population'])


def history(state):
    rows=[]
    for m in sorted(state['missions'].values(),key=lambda m:m['sequence']):
        q=m['request']
        if q['kind']!='population':continue
        row=dict(id=q['id'],status=m['status'],population=q['size'],strategy=q['strategy'],
                 group_budget=None if q['strategy']=='full' else q['groups'])
        if m['status']=='complete':
            r=m['result']
            row.update(result_status=r['status'],receipt=m['receipt'],
                       model_anchor=r['model']['model_anchor'],
                       recruited_groups=len(r['model']['recruited_groups']),
                       fitting_units=r['model']['fitting_units'],encoders=r['execution']['encoders'],
                       outputs=r['execution']['outputs'],audit_pass=r['audit_pass'])
        rows.append(row)
    return dict(capacity=MAX_MISSIONS,pending=sum(r['status']=='pending' for r in rows),
                completed=sum(r['status']=='complete' for r in rows),rows=rows)
