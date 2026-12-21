"""Replay the optional interface on archived primary proposals, with target labels removed."""
import json
from unittest.mock import patch
from collections import Counter,defaultdict
from compare import read
from julius.core import require,canonical,fingerprint
from study20 import cases
from run20 import process
from fresh20 import batch
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def audit(rows,extra):
    counts=defaultdict(Counter)
    def add(panel,domain,decisions,truth):
        for d,y in zip(decisions,truth,strict=True):
            routes={'combined':d['combined'],'fixed':d['direct'] if domain=='bits' else d['julius']}
            for name,v in routes.items():
                w=int(v is not None and v!=y)
                h=int(v is None)
                counts[panel+'/'+name].update(correct=1-w-h,wrong=w,held=h,loss=6*w+h)
            counts[panel+'/compare']['different']+=int(routes['fixed']!=routes['combined'])
    for c,row in zip(cases(),rows,strict=True):
        def pairs(k):return [(c['inputs'][i],c['labels'][i]) for i in c[k]]
        order=c['audit']+c['pool']+c['target']
        r=dict(domain=c['domain'],train=list(zip(c['train'],c['training'])),audit=pairs('audit'),
               pool=pairs('pool'),targets=[c['inputs'][i] for i in c['target']])
        def replay(arm,parent,packet):
            require(canonical(packet['inputs'])==canonical([c['inputs'][i] for i in order]),'input order')
            a=next(a for a in row['attempts'] if a['arm']==arm)
            return dict(binding=fingerprint([arm,packet]),work=a['work'],cpu=a['cpu'],
                        values=[row['offers'][arm][i] for i in order])
        with patch('julius.live.invoke',replay):
            result=process(r,{'zero':'.','vincent':'.'})
        view=row['views']['projection']
        require([d['julius'] for d in result['decisions']]==[d['value'] for d in view['decisions']],'original')
        add('primary',c['domain'],result['decisions'],json.loads(canonical([y for x,y in pairs('target')])))
    for n,r,y in batch():add('fresh',r['domain'],extra[n]['decisions'],y)
    return counts


if __name__=='__main__':
    print(json.dumps(audit(read(ROOT/'live20.gz'),read(ROOT/'fresh20.gz')),indent=2,sort_keys=True))
