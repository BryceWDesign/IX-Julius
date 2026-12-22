"""Transfer only direction weights between six-bit and six-integer classifiers."""
import argparse
import json
from pathlib import Path
from julius.bundled import infer
from julius.neural import Network
from julius.routing import export,directions,route,transferred
from julius.selection import predict
from run_neural import checked,checkpoint
from run_plastic import history,policy


def run(req,source,prior=None,size=999,hint=None):
    domain=req['domain']
    if domain=='numbers':
        rows,_,inputs=history(req,source,prior)
        state=checkpoint(dict(format='plastic-1',source=source,rows=rows))
    elif domain=='bits':
        if prior is not None:
            raise ValueError('bit requests cannot resume numeric observations')
        validator=Network(2)
        rows=list(checked(req['train'],validator).items())
        checks=checked(req['audit']+req['pool'],validator)
        inputs=list(checks)+list(map(tuple,req['targets']))
        for x in inputs:
            validator.vector(x)
        if (len(rows)!=40 or len(inputs)!=24 or len(set(inputs))!=24 or
                set(inputs).intersection(dict(rows))):
            raise ValueError('bad bit partition')
        state=None
    else:
        raise ValueError('expected bits or numbers')
    weights=directions(hint,domain)
    chosen,tally,work=route(rows,size,weights)
    scores=(transferred(weights,rows,inputs) if chosen=='transfer' else
            predict(sorted(rows),inputs,size,chosen)[chosen])
    base=infer(req)
    passed,answers=policy(base,req,scores)
    return dict(source=source,domain=domain,rows=len(rows),size=size,strategy=chosen,
                validation=tally,work=work,baseline=base,audit_pass=passed,
                scores=scores[-len(req['targets']):],experimental=answers),state,export(domain,rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('request',type=Path)
    p.add_argument('--source',required=True)
    p.add_argument('--resume',type=Path)
    p.add_argument('--save',type=Path)
    p.add_argument('--hint',type=Path)
    p.add_argument('--export',type=Path)
    p.add_argument('--size',type=int,default=999)
    a=p.parse_args()
    if a.save and a.export and a.save.resolve()==a.export.resolve():
        p.error('choose distinct output files')
    if any(path and path.exists() for path in (a.save,a.export)):
        p.error('output already exists')
    def read(path):
        return json.loads(path.read_bytes()) if path else None
    result,state,hint=run(read(a.request),a.source,read(a.resume),a.size,read(a.hint))
    if a.save and state is None:
        p.error('only numbers supports --save')
    for path,body in ((a.save,state),(a.export,hint)):
        if path:
            with path.open('x',encoding='utf8') as f:
                json.dump(body,f)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
