"""Run a bounded native neural population beside the unchanged bundled engines."""
import argparse
import json
from pathlib import Path
from julius.core import canonical, fingerprint, require
from julius.bundled import infer
from julius.live import Batch
from julius.population import CAPACITY, DEFAULT_GROUPS, STRATEGIES, Population, learn, predict, settings


def validate(request):
    require(type(request) is dict and set(request) == {'domain','train','audit','pool','targets'},
            'request fields')
    domain = request['domain']
    require(domain in ('bits','numbers'), 'six-input binary classification only')
    train,audit,pool,targets = [request[k] for k in ('train','audit','pool','targets')]
    require(all(type(v) is list for v in (train,audit,pool,targets)), 'request partitions')
    require(1 <= len(train) <= 40 and len(audit) >= 1 and len(pool) >= 2 and len(targets) >= 1
            and len(audit)+len(pool)+len(targets) <= 24, 'partition bounds')
    if domain == 'numbers':
        require(len(train) == 10 and len(audit) <= 4, 'numeric label budget')
    def vector(x):
        require(type(x) in (list,tuple) and len(x)==6 and all(type(v) is int and
                 (abs(v)<=6 if domain=='numbers' else v in (0,1)) for v in x), 'six-input vector')
        return tuple(x)
    def pairs(rows):
        result = []
        for row in rows:
            require(type(row) in (tuple,list) and len(row)==2, 'labeled pair')
            x,y=row
            require(type(y) is int and y in (0,1), 'binary label')
            result.append((vector(x),y))
        return result
    t,a,p = map(pairs,(train,audit,pool))
    targets = [vector(x) for x in targets]
    combined = [x for x,_ in t+a+p]+targets
    require(len(set(combined)) == len(combined), 'partition overlap or duplicate input')
    # Check the actual native host contract before allocating the population.
    inputs = [x for x,_ in a+p]+targets
    Batch(context='population-validation',domain=domain,root='host',training=t,inputs=inputs,
          audit=list(range(len(a))),pool=list(range(len(a),len(a+p))),targets=list(range(len(a+p),len(inputs))),
          methods=('projection',))
    return t,a,p,targets


def frozen(request, size=CAPACITY, groups=DEFAULT_GROUPS, strategy='recruit'):
    settings(size,groups,strategy)
    train,audit,pool,targets = validate(request)
    net = Population(size,numeric=request['domain']=='numbers')
    head, model = learn(net,train,groups,strategy)
    inputs = [x for x,_ in audit+pool]+targets
    scores, execution = predict(net,head,inputs)
    evidence = dict(model=model,execution=execution,scores=scores,
                    input_anchor=fingerprint(inputs))
    evidence['freeze_anchor'] = fingerprint(evidence)
    return evidence


def admission(request, evidence, baseline):
    """Apply the original conservative gate to already-frozen scores."""
    n, p = len(request['audit']),len(request['pool'])
    checks = list(range(n))+[n+i for i in baseline['probes']]
    require(len(set(checks))==len(checks) and all(type(i) is int and n<=i<n+p
            for i in checks[n:]), 'invalid probe indices')
    scores = evidence['scores']
    require(len(scores)==n+p+len(request['targets']), 'score width')
    observed = request['audit']+request['pool']
    passed = all(scores[i]!=.5 and int(scores[i]>=.5)==observed[i][1] for i in checks)
    permitted = passed and evidence['model']['training_consistent']
    decisions=[]
    for d,score in zip(baseline['decisions'],scores[n+p:],strict=True):
        proposal = int(score>=.5) if permitted and abs(score-.5)>=.10 else None
        eligible = d['status']!='conflict' and all(d[k] is None for k in
                                                    ('combined','julius','direct'))
        decisions.append(dict(score=score,neural=proposal,eligible=eligible,
                              experimental=proposal if eligible else d['combined']))
    return dict(audit_pass=passed,checks=len(checks),decisions=decisions)


def run(request,size=CAPACITY,groups=DEFAULT_GROUPS,strategy='recruit'):
    evidence = frozen(request,size,groups,strategy)
    baseline = infer(request)
    result = dict(format='julius-population-v1',request_anchor=fingerprint(request),
                  **evidence,baseline=baseline,**admission(request,evidence,baseline))
    result['receipt_anchor']=fingerprint(result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('request',type=Path)
    parser.add_argument('--size',type=int,default=CAPACITY)
    parser.add_argument('--groups',type=int,default=DEFAULT_GROUPS)
    parser.add_argument('--strategy',choices=STRATEGIES,default='recruit')
    parser.add_argument('--verify-receipt',type=Path,help='recompute and compare a prior JSON result')
    args=parser.parse_args()
    result=run(json.loads(args.request.read_bytes()),args.size,args.groups,args.strategy)
    if args.verify_receipt:
        require(canonical(result)==canonical(json.loads(args.verify_receipt.read_bytes())),
                'population receipt mismatch')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
