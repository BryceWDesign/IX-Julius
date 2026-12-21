"""Compatibility boundary for completed projection batches from the trusted host."""
from functools import lru_cache
from pathlib import Path
import json
from .core import canonical,fingerprint,normalize,require,token
from .live import SOURCES,Batch
from .memory import Memory

SCHEMA='ix-julius/closed-batch/1'
MODES=('julius','combined')


@lru_cache(1)
def implementation():
    root=Path(__file__).resolve().parent.parent
    names=['run20.py','score20.py']+['julius/'+n+'.py' for n in
           ('core','live','policy','worker','spatial','memory','compat')]
    return fingerprint({n:(root/n).read_text(encoding='utf8') for n in names})


def layout(r):
    return [r['domain'],*[[x for x,y in r[k]] for k in ('train','audit','pool')],r['targets']]


def binding(r,scope,revision,origin):
    require(set(r)=={'domain','train','audit','pool','targets'},'request')
    require(all(token(v) for v in (scope,revision,origin)),'context')
    domain,train,audit,pool,targets=layout(r)
    a=len(audit)
    n=a+len(pool)
    q=audit+pool+targets
    b=Batch(context=scope,domain=domain,root=origin,training=r['train'],inputs=q,
            audit=list(range(a)),pool=list(range(a,n)),targets=list(range(n,len(q))),
            methods=('projection',))
    probes=[i-a for i in b.choices['projection']]
    facts=list(r['train'])+list(r['audit'])+[r['pool'][i] for i in probes]
    identity=dict(schema=SCHEMA,scope=scope,revision=revision,origin=origin,
                  parents=SOURCES,code=implementation(),domain=domain,engines=b.arms,
                  probes=probes,request=fingerprint([layout(r),facts]))
    return identity,facts


def validate(meta,result,targets):
    require(set(result)=={'decisions','engines','audit_pass','direct_pass','work','probes'},'response')
    require(canonical(result['probes'])==canonical(meta['probes']) and
            result['engines']==meta['engines'],'parent or selection drift')
    gates=result['audit_pass']
    require(set(gates)==set(meta['engines']) and all(type(v) is bool for v in gates.values())
            and type(result['direct_pass']) is bool,'audit')
    require(len(result['decisions'])==len(targets),'incomplete')
    for d in result['decisions']:
        require(set(d)=={'julius','direct','combined','status','parents'},'decision')
        p=d['parents']
        require(set(p)<={'zero','vincent'} and all(gates[k] for k in p),'audit bypass')
        unique={normalize(meta['domain'],v,answer=True) for v in p.values()}
        status=('conflict' if len(unique)>1 else 'agreement' if len(p)==2 else 'single' if p else 'withheld')
        a=next(iter(unique)) if len(unique)==1 else None
        b=d['direct']
        if b is not None:
            require(result['direct_pass'],'direct bypass')
            b=normalize(meta['domain'],b,answer=True)
        c=None if status=='conflict' else b if a is None else a if b is None or a==b else None
        require(canonical([status,a,c])==canonical([d['status'],d['julius'],d['combined']]),'decision drift')


def build(r,result,scope,revision,origin,generation,withdrawn=()):
    require(type(generation) is int and generation>=0,'generation')
    meta,facts=binding(r,scope,revision,origin)
    validate(meta,result,r['targets'])
    graph=Memory(scope,revision,r['domain'])
    roots=[graph.record('observation',origin,x,y) for x,y in facts]
    refs={k:[] for k in MODES}
    for x,d in zip(r['targets'],result['decisions'],strict=True):
        for k in MODES:
            ref=None if d[k] is None else graph.record('prediction',k,x,d[k],roots)
            refs[k].append(ref)
    for i in withdrawn:
        require(type(i) is int and 0<=i<len(roots),'root')
        graph.withdraw(roots[i],'source withdrawn')
    return canonical(dict(meta=meta,generation=generation,withdrawn=withdrawn,
                          result=result,head=graph.head,events=json.loads(graph.dump()),refs=refs))


def receipt(packet):
    return fingerprint(json.loads(packet))


def resume(packet,expected,r,scope,revision,origin,generation):
    require(type(packet) is bytes and len(packet)<=16000000,'packet')
    obj=json.loads(packet)
    require(canonical(obj)==packet and fingerprint(obj)==expected,'receipt')
    require(build(r,obj['result'],scope,revision,origin,generation,obj['withdrawn'])==packet,'binding')
    graph=Memory.restore(canonical(obj['events']),(scope,revision,r['domain']),obj['head'])
    outputs={}
    for k,refs in obj['refs'].items():
        outputs[k]=[d[k] if ref is not None and graph.active(ref) else None
                    for ref,d in zip(refs,obj['result']['decisions'],strict=True)]
    return outputs,graph
