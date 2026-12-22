"""Direct spline learning on bounded numeric streams, with guarded experimental fills."""
import argparse
import json
from pathlib import Path
from julius.bundled import infer
from julius.neural import Network
from julius.plastic import Plastic
from run_neural import checked,checkpoint


def history(req, source, prior):
    if req['domain']!='numbers' or not isinstance(source,str) or not source.strip():
        raise ValueError('numbers and explicit source revision required')
    validator = Network(2,numeric=True)
    train = checked(req['train'],validator)
    checks = checked(req['audit']+req['pool'],validator)
    inputs = list(checks)+list(map(tuple,req['targets']))
    for x in inputs:
        validator.vector(x)
    if len(train)!=10 or len(inputs)!=24 or len(set(inputs))!=24:
        raise ValueError('expected ten labels and 24 disjoint queries')
    bank = {}
    if prior is not None:
        data = prior['data']
        if (checkpoint(data)!=prior or data['format']!='plastic-1' or
                data['source']!=source or not 10<=len(data['rows'])<=80):
            raise ValueError('wrong source or invalid checkpoint')
        bank = checked(data['rows'],validator)
    for x,y in train.items():
        if x in bank and bank[x]!=y:
            raise ValueError('changed observation')
        bank[x]=y
    if len(bank)>80 or set(inputs).intersection(bank):
        raise ValueError('history overflow or query leakage')
    return list(bank.items()),checks,inputs


def policy(base,req,scores):
    pairs = req['audit']+req['pool']
    checks = list(range(len(req['audit'])))+[len(req['audit'])+p for p in base['probes']]
    passed = all(abs(scores[i])>=.15 and int(scores[i]>0)==pairs[i][1] for i in checks)
    out = []
    for d,s in zip(base['decisions'],scores[len(pairs):],strict=True):
        eligible = d['status']!='conflict' and all(d[k] is None for k in ('combined','direct','julius'))
        out.append(int(s>0) if passed and eligible and abs(s)>=.45 else d['combined'])
    return passed,out


def run(req,source,prior=None,size=999,train=True):
    rows,_,inputs = history(req,source,prior)
    model = Plastic(rows,size=size,train=train)
    scores = list(map(model.score,inputs))
    base = infer(req)
    passed,answers = policy(base,req,scores)
    state = checkpoint(dict(format='plastic-1',source=source,rows=rows))
    return dict(source=source,rows=len(rows),size=size,plasticity=train,baseline=base,
                scores=scores[-len(req['targets']):],audit_pass=passed,experimental=answers),state


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('request',type=Path)
    p.add_argument('--source',required=True)
    p.add_argument('--resume',type=Path)
    p.add_argument('--save',type=Path)
    p.add_argument('--size',type=int,default=999)
    p.add_argument('--freeze',action='store_true')
    a=p.parse_args()
    prior=json.loads(a.resume.read_bytes()) if a.resume else None
    result,state=run(json.loads(a.request.read_bytes()),a.source,prior,a.size,not a.freeze)
    if a.save:
        with a.save.open('x',encoding='utf8') as f:
            json.dump(state,f)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
