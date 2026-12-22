"""Separate numeric stream with fail-closed checkpoint admission."""
import argparse
import json
from pathlib import Path
from julius.continual import Memory
from julius.bundled import infer
from run_neural import checked, checkpoint


def snapshot(mem):
    return checkpoint(dict(format='numeric-stream-1',source=mem.source,
                           size=len(mem.net.units),stages=list(mem.stages)))


def restore(prior,source,size):
    mem = Memory(source,size)
    if prior is not None:
        data = prior['data']
        if (checkpoint(data)!=prior or data['format']!='numeric-stream-1'
                or data['source']!=source or data['size']!=size
                or not 1<=len(data['stages'])<=8):
            raise ValueError('invalid source, size or checkpoint')
        for stage in data['stages']:
            mem.observe(stage)
        if snapshot(mem)['sha256']!=prior['sha256']:
            raise ValueError('noncanonical replay')
    return mem


def run(req,source,size=999,prior=None):
    if req['domain']!='numbers':
        raise ValueError('numbers domain required')
    mem = restore(prior,source,size)
    others = checked(req['audit']+req['pool'],mem.net)
    inputs = list(others)+list(map(tuple,req['targets']))
    if len(inputs)!=24 or len(set(inputs))!=24 or set(inputs).intersection(mem.seen):
        raise ValueError('query reuse or training leakage')
    before = len(mem.seen)
    mem.observe(req['train'])
    if set(inputs).intersection(mem.seen):
        raise ValueError('training leakage')
    hybrid, simple, plan = mem.predict(inputs)
    base = infer(req)
    n = len(req['audit'])
    checks = list(range(n))+[n+i for i in base['probes']]
    def passed(values):
        return all(values[i]==others[inputs[i]] for i in checks)
    allow = passed(hybrid)
    control = passed(simple)
    contradiction = any(simple[i] is not None and simple[i]!=others[inputs[i]] for i in checks)
    decisions = []
    for j,d in enumerate(base['decisions'],len(others)):
        eligible = d['status']!='conflict' and all(d[k] is None for k in
                                                   ('combined','direct','julius'))
        decisions.append(dict(experimental=hybrid[j] if allow and eligible else d['combined'],
                              control=simple[j] if control and eligible else d['combined']))
    result = dict(baseline=base, decisions=decisions, source=source, stages=len(mem.stages),
                  retained=before, added=len(mem.seen)-before, rules=len(mem.rules),
                  audit_pass=allow, contradiction=contradiction, execution=plan,
                  population=len(mem.net.units), training_steps=mem.net.steps)
    return result, None if contradiction else snapshot(mem)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('request',type=Path)
    p.add_argument('--source',required=True)
    p.add_argument('--size',type=int,default=999)
    p.add_argument('--resume',type=Path)
    p.add_argument('--save',type=Path)
    a=p.parse_args()
    prior=json.loads(a.resume.read_bytes()) if a.resume else None
    result,state=run(json.loads(a.request.read_bytes()),a.source,a.size,prior)
    if a.save:
        if state is None:
            p.error('check contradiction; no checkpoint written')
        with a.save.open('x',encoding='utf8') as f:
            json.dump(state,f)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
