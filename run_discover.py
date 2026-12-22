"""Opt-in discovery of paired value groups on six-integer streams."""
import argparse
import json
from pathlib import Path
from julius.bundled import infer
from julius.factors import Discovery
from run_neural import checked,checkpoint


def snapshot(mem):
    return checkpoint(dict(format='paired-stream-1',source=mem.source,
                           size=len(mem.net.units),stages=list(mem.stages)))


def restore(source,size,prior):
    mem = Discovery(source,size)
    if prior is not None:
        data = prior['data']
        if (checkpoint(data)!=prior or data['format']!='paired-stream-1' or
                data['source']!=source or data['size']!=size or not 1<=len(data['stages'])<=8):
            raise ValueError('invalid source, population or checkpoint')
        for stage in data['stages']:
            mem.observe(stage)
        if snapshot(mem)['sha256']!=prior['sha256']:
            raise ValueError('noncanonical history')
    return mem


def run(req,source,size=999,prior=None):
    if req['domain']!='numbers':
        raise ValueError('numbers domain required')
    mem = restore(source,size,prior)
    others = checked(req['audit']+req['pool'],mem.net)
    xs = list(others)+list(map(tuple,req['targets']))
    mem.observe(req['train'])
    if len(xs)!=24 or len(set(xs))!=24 or set(xs).intersection(mem.seen):
        raise ValueError('query reuse or leakage')
    offers,head = mem.proposals(xs)
    base = infer(req)
    n = len(req['audit'])
    checks = list(range(n))+[n+p for p in base['probes']]
    passed = {k:all(v[i]==others[xs[i]] for i in checks) for k,v in offers.items()}
    def contradiction(k):
        return any(offers[k][i] is not None and offers[k][i]!=others[xs[i]] for i in checks)
    # Never let a failed control select a replacement using the check labels.
    blocked = (contradiction('graph') and (not mem.rules or contradiction('threshold')))
    decisions = []
    for j,d in enumerate(base['decisions'],len(others)):
        eligible = d['status']!='conflict' and all(d[k] is None for k in ('combined','direct','julius'))
        row = {k:v[j] if eligible and passed[k] else d['combined'] for k,v in offers.items()}
        if eligible:
            votes = [offers[k][j] for k in ('neural','graph','raw')]
            row['experimental'] = (votes[0] if not blocked and all(passed[k] for k in
                 ('neural','graph','raw')) and len(set(votes))==1 else None)
        else:
            row['experimental'] = d['combined']
        decisions.append(row)
    return dict(baseline=base,decisions=decisions,checks=passed,blocked=blocked,
                source=source,rows=len(mem.seen),population=len(mem.net.units),
                pairs=list(head.fitted),symbolic_pairs=list(head.graphs),
                threshold_count=len(mem.rules)),None if blocked else snapshot(mem)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('request',type=Path)
    p.add_argument('--source',required=True)
    p.add_argument('--size',type=int,default=999)
    p.add_argument('--resume',type=Path)
    p.add_argument('--save',type=Path)
    a = p.parse_args()
    result,state = run(json.loads(a.request.read_bytes()),a.source,a.size,
                       json.loads(a.resume.read_bytes()) if a.resume else None)
    if a.save:
        if state is None:
            p.error('inconsistent checks, no checkpoint saved')
        with a.save.open('x',encoding='utf8') as f:
            json.dump(state,f)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
