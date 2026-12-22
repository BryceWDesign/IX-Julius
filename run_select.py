"""Opt-in training-only policy selection over Julius numeric histories."""
import argparse
import json
from pathlib import Path
from julius.bundled import infer
from julius.selection import select,predict
from run_neural import checkpoint
from run_plastic import history,policy


def run(req,source,prior=None,size=999):
    rows,_,inputs=history(req,source,prior)
    chosen,tally=select(rows,size)
    scores=predict(sorted(rows),inputs,size,only=chosen)[chosen]
    base=infer(req)
    passed,answers=policy(base,req,scores)
    state=checkpoint(dict(format='plastic-1',source=source,rows=rows))
    return dict(source=source,rows=len(rows),size=size,strategy=chosen,
                validation=tally,baseline=base,audit_pass=passed,
                scores=scores[-len(req['targets']):],experimental=answers),state


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('request',type=Path)
    p.add_argument('--source',required=True)
    p.add_argument('--resume',type=Path)
    p.add_argument('--save',type=Path)
    p.add_argument('--size',type=int,default=999)
    a=p.parse_args()
    result,state=run(json.loads(a.request.read_bytes()),a.source,
                     json.loads(a.resume.read_bytes()) if a.resume else None,a.size)
    if a.save:
        with a.save.open('x',encoding='utf8') as f:
            json.dump(state,f)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
