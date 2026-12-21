import sys,gzip,json
from random import Random
from collections import Counter,defaultdict
from pathlib import Path
from julius.core import require,canonical,fingerprint
from julius.challenger import Proposal
from score16 import load
from score18 import native_answers,outcome
from worlds19 import SEEDS,LAWS,make

METHODS=('challenge','random','region','continue','rival')


def evaluate(records):
    require(set(records)==set(map(str,SEEDS)),'seeds')
    counts=defaultdict(Counter)
    unit=defaultdict(Counter)
    logs=[]
    for seed in SEEDS:
        t,known,normal,hidden,test,law=make(seed)
        native,shared=native_answers(records[str(seed)],t,known)
        native,shared=native[4:],shared[4:]
        for mode in ('open','blocked'):
            pool=sorted(normal+hidden if mode=='open' else normal)
            Random(seed+55555).shuffle(pool)
            for name in LAWS:
                def read(x):
                    require(x in pool and x not in test,'boundary')
                    return law(x,name)
                proposal=Proposal(known,pool,test,read)
                def gate(p):
                    return [y if proposal.base(x)==v else None for x,v,y in zip(test,native,p,strict=True)]
                draft=gate(proposal.pred)
                traces={m:proposal.evaluate(m,read) for m in METHODS}
                logs.append(dict(seed=seed,mode=mode,law=name,initial=proposal.history,draft=draft,traces=traces))
                truth=[law(x,name) for x in test]
                for budget in (4,6):
                    curves={k:gate(v[budget-4]['pred']) for k,v in traces.items() if k!='rival'}
                    curves.update(rival=traces['rival'][budget-4]['pred'],direct=traces['challenge'][budget-4]['pred'],
                                  draft=draft,abstain=[None]*len(test))
                    for method,pred in curves.items():
                        c=outcome(pred,truth,shared)
                        if method in METHODS[:3]:
                            c['veto']=int(traces[method][budget-4]['veto'])
                            c['prevented']=sum(y is not None and y!=b and z is None for y,b,z in zip(draft,truth,pred))
                            c['lost']=sum(y==b and z is None for y,b,z in zip(draft,truth,pred))
                        for group in (name,'all'):
                            counts[f'{mode}/{group}/{budget}/{method}'].update(c)
                        if mode=='open' and budget==4:unit[seed][method]+=c['loss']
    margins={}
    for m in (*METHODS[1:],'abstain'):
        d=[u[m]-u['challenge'] for u in unit.values()]
        margins[m]=[sum(d),sum(d)-max(d)]
    passed=(all(min(pair)>0 for pair in margins.values()) and
            all(counts['open/'+n+'/4/challenge']['wrong']==0 for n in LAWS[-2:]) and
            counts['blocked/all/4/challenge']['held']==len(SEEDS)*len(LAWS)*8)
    return dict(counts=counts,margins=margins,passed=passed,digest=fingerprint(logs)),logs


if __name__=='__main__':
    summary,logs=evaluate(load(sys.argv[1]))
    with Path(sys.argv[2]).open('xb') as f:f.write(gzip.compress(canonical(logs),mtime=0))
    print(json.dumps(summary,sort_keys=True,indent=2))
