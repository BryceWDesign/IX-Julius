"""Explore delayed publication without letting later results inform the first answer."""
from collections import Counter,defaultdict
from julius.core import require
from score12 import load,MAIN,STRESS
from study12 import setup
import json


def study(records,logs):
    by_key={(scope,name):r for scope,name,r in logs}
    totals=defaultdict(lambda:defaultdict(Counter))
    pairs=0
    for rec in records:
        d,_,scope,law=setup(rec['seed'],rec['layout'])
        a=by_key[scope,'bad_stage']
        b=by_key[scope,'false_rejection']
        require(a['events'][:3]==b['events'][:3] and a['heads'][:3]==b['heads'][:3],'receipt mismatch')
        require(all(a['forecasts'][k][:2]==b['forecasts'][k][:2] for k in a['forecasts']),'history mismatch')
        require(all(law(x,0)!=law(x,1) for x in d['target']),'not opposite')
        pairs+=1
        for name,(rule,*_) in {**MAIN,**STRESS}.items():
            r=by_key[scope,name]
            for mode in ('immediate','delay_trial','delay_all'):
                delayed=mode=='delay_all' or (mode=='delay_trial' and r['events'][1][2]=='provisional')
                c=Counter(correct=0,wrong=0,held=0,correct_lost=0,wrong_prevented=0)
                for i,batch in enumerate(r['forecasts']['guarded']):
                    for j,(v,x) in enumerate(zip(batch,d['target'],strict=True)):
                        y=law(x,rule)^int(name=='hidden' and j==0)
                        if i==0 and delayed and v is not None:
                            c['correct_lost' if v==y else 'wrong_prevented']+=1
                            v=None
                        c['held' if v is None else 'correct' if v==y else 'wrong']+=1
                c['loss']=6*c['wrong']+c['held']
                for g in (name,'primary' if name in MAIN else 'stress'):totals[g][mode].update(c)
    return dict(opposite_pairs=pairs,results=totals)


if __name__=='__main__':
    print(json.dumps(study(load('live12.gz'),load('traces12.gz')),sort_keys=True,indent=2))
