"""Host simulator. Stage decisions are sealed before target scoring."""
import sys,gzip,json
from pathlib import Path
from collections import defaultdict,Counter
from julius.core import require,fingerprint,canonical,ContractError
from julius.repair import Repair,correct,joint
from study12 import setup,JOBS

ROOT=Path(__file__).resolve().parent
# underlying rule, source inversion, calibration corruption, first check corruption
MAIN={'unchanged':(0,0,0,0),'source':(0,1,0,0),'rule':(1,0,0,0),
      'substitute':(2,0,0,0),'both':(1,1,0,0),'bad_fit':(0,0,1,0),
      'bad_stage':(0,0,1,1),'bad_substitute':(2,0,1,1)}
STRESS={'reference':(0,0,0,0),'false_rejection':(1,0,0,0),
        'hidden':(0,0,0,0),'false_final':(1,0,0,0)}
POLICIES=('keep','quarantine','raw','direct','automatic','no_rollback','guarded')
PHASES=('stage','review','recovery')


def load(path):
    return json.loads(gzip.decompress((ROOT/path).read_bytes()))


def decisions(scope,points,original,fit,batches,known):
    """Only the current batch is consumed before each phase output."""
    transaction=Repair(scope,points,original)
    heads=[transaction.head]
    initial=transaction.read(heads[0])
    def calibrate():
        reported,values=next(batches)
        return fit(values),fit(correct(known,reported,values))
    def audit():
        reported,values=next(batches)
        return correct(known,reported,values)
    def capture():
        try:transaction.read(heads[-1])
        except ContractError:pass
        else:raise AssertionError('retired receipt accepted')
        heads.append(transaction.head)
        return transaction.read(heads[-1])
    raw,trial=calibrate()
    transaction.stage(trial,audit())
    first=capture()
    transaction.review(audit())
    second=capture()
    latest,new=calibrate()
    transaction.recover(new,audit())
    third=capture()
    def direct(a,b):
        v=joint(a['native'])[12:]
        return [v,v,joint(b['native'])[12:]]
    forecasts=dict(keep=[initial]*3,quarantine=[[None]*8]*3,raw=direct(raw,latest),
                   direct=direct(trial,new),automatic=[first,initial,third],
                   no_rollback=[first,first,third],guarded=[first,second,third])
    return dict(events=transaction.events,heads=heads,forecasts=forecasts)


def episode(record,name,profile):
    d,prior,scope,law=setup(record['seed'],record['layout'])
    code,source,bad,early=profile
    train=d['train']+d['audit']
    coords=[x for x,y in train]
    known=train[0][1]
    def fit(values):
        rows=[[x,y] for x,y in zip(coords,values,strict=True)]
        entry=record['fits'][fingerprint(rows)]
        require(canonical(entry['data'])==canonical(rows),'wrong calibration')
        return entry
    def batch(xs,error):
        # The reference is a separate calibration fixture with an expected bit.
        return known^source^int(name=='reference'),[law(x,code)^source^error for x in xs]
    def stream():
        yield batch(coords,bad)
        yield batch(d['pool'][:4],early)
        yield batch(d['pool'][4:8],int(name=='false_rejection'))
        yield batch(coords,0)
        yield batch(d['pool'][8:],int(name=='false_final'))
    result=decisions(scope,d['pool']+d['target'],fit([y for x,y in train]),fit,stream(),known)
    labels=[law(x,code)^int(name=='hidden' and i==0) for i,x in enumerate(d['target'])]
    return result,labels


def transitions(before,after,labels):
    c=Counter()
    for a,b,y in zip(before,after,labels,strict=True):
        if a==b:continue
        def tag(v):return 'held' if v is None else 'correct' if v==y else 'wrong'
        c[tag(a)+'_to_'+tag(b)]+=1
    return c


def evaluate(records,reverse=False):
    require([(r['seed'],r['layout']) for r in records]==JOBS,'inventory')
    scores=defaultdict(lambda:defaultdict(Counter))
    changes=defaultdict(lambda:defaultdict(Counter))
    actions=defaultdict(Counter)
    logs=[]
    profiles={**MAIN,**STRESS}
    for rec in (records[::-1] if reverse else records):
        for name in (list(profiles)[::-1] if reverse else profiles):
            r,labels=episode(rec,name,profiles[name])
            logs.append([rec['scope'],name,r])
            main=name in MAIN
            group='primary' if main else 'stress'
            stages=r['forecasts']['guarded']
            for g in (group,name):
                for phase,event in zip(PHASES,r['events'][1:],strict=True):
                    actions[g][phase+'_'+event[2]]+=1
                for label,a,b in [('stage',r['forecasts']['keep'][0],stages[0]),
                                  ('review',stages[0],stages[1]),('recovery',stages[1],stages[2])]:
                    changes[g][label].update(transitions(a,b,labels))
            for k,outputs in r['forecasts'].items():
                for phase,preds in zip(PHASES,outputs,strict=True):
                    c=Counter(correct=0,wrong=0,held=0)
                    for v,y in zip(preds,labels,strict=True):
                        c['held' if v is None else 'correct' if v==y else 'wrong']+=1
                    c['loss']=c['held']+6*c['wrong']
                    for g in [name,group,group+'_'+phase]+([rec['seed']] if main else []):
                        scores[g][k].update(c)
    def gap(drop=None):
        def loss(k):return scores['primary'][k]['loss']-(scores[drop][k]['loss'] if drop else 0)
        return min(loss(k) for k in POLICIES if k!='guarded')-loss('guarded')
    gaps={str(s):gap(s) for s in sorted({s for s,l in JOBS})}
    logs.sort(key=lambda r:r[:2])
    return dict(results={g:t for g,t in scores.items() if isinstance(g,str)},actions=actions,
                changes=changes,margin=gap(),leave_out=gaps,passed=min([gap(),*gaps.values()])>0,
                digest=fingerprint(logs)),logs


if __name__=='__main__':
    rev='--reverse' in sys.argv
    result,logs=evaluate(load('reverse12.gz' if rev else 'live12.gz'),rev)
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(logs),mtime=0))
    print(json.dumps(result,sort_keys=True,indent=2))
