"""One fresh interpreter, one parent, one request. No evaluator imports."""
import json
import sys
import hashlib
import time

def validate(r):
    if type(r)!=dict or set(r)!={'domain','training','inputs'}:
        raise ValueError('unexpected envelope')
    binary=r['domain']=='bits'
    if r['domain'] not in ('bits','numbers') or len(r['training'])!=(40 if binary else 10) or len(r['inputs'])!=24:
        raise ValueError('budget')
    rows=[]
    for example in r['training']:
        if type(example)!=dict or set(example)!={'x','y'} or type(example['y'])!=int:
            raise ValueError('training schema')
        if binary and example['y'] not in (0,1):
            raise ValueError('training label')
        rows.append(example['x'])
    rows.extend(r['inputs'])
    for x in rows:
        if type(x)!=list or not 2<=len(x)<=8 or any(type(a)!=int or abs(a)>6 for a in x):
            raise ValueError('inputs must be bare integer arrays')
        if binary and (len(x)!=6 or set(x)-{0,1}):
            raise ValueError('binary domain')
    if len(set(map(tuple,rows)))!=len(rows):
        raise ValueError('overlap')

def predict(arm,r):
    validate(r)
    train,query=r['training'],r['inputs']
    if arm=='vincent':
        if r['domain']=='bits':
            from vincent.factorization import investigate_factorization
            out=investigate_factorization({'factorization':dict(channels=6,observations=train,queries=query)})
            return [p['full'] for p in out['predictions']],dict(out['work'],truncated=out['search_truncated'])
        from vincent.numeric import investigate_numeric
        out=investigate_numeric({'numeric':dict(observations=train,queries=query)})
        return [p['preferred'] for p in out['predictions']],out['work']
    if r['domain']=='bits':
        from ix_zero.cumulative_v10 import Trace,fit,fit_raw_tree,raw_features
        fn={'tree':fit_raw_tree,'zero':fit}[arm]
        program,work=fn([t['x'] for t in train],[t['y'] for t in train],raw_features(2))
        answers=[]
        work['forecast_reads']=0
        for i,x in enumerate(query):
            tr=Trace(str(i),2,lambda a,b:x[a*3+b],{})
            answers.append(tr.evaluate(program) if program else None)
            work['forecast_reads']+=len(tr.receipts)
        return answers,work
    from ix_zero import adaptive,structural
    learner=adaptive.Episode('opaque',[(t['x'],t['y']) for t in train],{})
    result=learner.search(30000)
    terms=result['candidates']
    costs=[structural.cost(t) for t in terms]
    best=[t for t,c in zip(terms,costs) if c==min(costs)]
    answers=[]
    for x in query:
        values=[structural.evaluate(t,structural.data(x),{}) for t in best]
        val=values[0] if values and all(y==values[0] for y in values) else None
        answers.append(val if type(val)==int else None)
    return answers,dict(search_evaluations=learner.used,terms=len(terms),forecast_evaluations=len(best)*len(query))

if __name__=='__main__':
    sys.path.insert(0,sys.argv[2])
    r=json.load(sys.stdin)
    ans,work=predict(sys.argv[1],r)
    try:
        import resource
        peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    except ImportError:
        peak=None
    binding=hashlib.sha256(json.dumps([sys.argv[1],r],sort_keys=True,separators=(',',':')).encode()).hexdigest()
    print(json.dumps(dict(binding=binding,values=ans,work=work,cpu=time.process_time(),rss=peak)))
