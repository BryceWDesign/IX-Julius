"""Rebuild all evaluation inputs, qualify readers, score paired outcomes."""
from collections import Counter,defaultdict
import sys,json
from julius.core import canonical,require,fingerprint
from julius.operation import decide,Operation
from julius.referee import arbitrate
from score13 import votes
from score16 import direct,load
from study17 import jobs
from worlds17 import arc


def score(data):
    groups=defaultdict(lambda:defaultdict(Counter))
    events=defaultdict(Counter)
    units=defaultdict(lambda:defaultdict(Counter))
    inventory=list(jobs())
    require(sorted(data)==sorted(n for n,*_ in inventory),'inventory')
    for name,src,cases,feature in inventory:
        unit,family=name.split('-')
        domain='synthetic' if src else 'grids'
        if not src:unit=family
        keys=[domain,family] if src else [domain]
        saved=data[name]
        d=decide(src) if src else None
        require(canonical(d)==canonical(saved['decision']),'induction')
        require(saved['inputs']==fingerprint([src,[t for t,_,_ in cases]]),'inputs')
        op=Operation(d['op']) if d and d['op'] else None
        for key in keys:
            events[key]['suites']+=1
            if op:
                events[key]['learned']+=1
                events[key]['exact']+=int(list(op.compile())==feature)
        for row,(t,labels,answers) in zip(saved['rows'],cases,strict=True):
            query=set(t['target'])
            require(len(query)==24 and len(answers)==16,'query')
            for task in [t]+(src or []):
                observed=[x for x,y in task['train']+task['audit']]
                require(len(set(observed))==len(observed) and query.isdisjoint(observed),'leak')
            z,v=row['z'],row['v']
            require(z['admitted'] or z['preds']==[None]*24,'zero gate')
            require(v['audit'] or v['preds']==[None]*24,'vincent gate')
            pred=arbitrate(z['preds'],v['preds'],labels)
            prior=votes(dict(zero=z['preds'][8:],vincent=v['preds'][8:],admitted=z['admitted'],audit=v['audit']))
            require(pred['combined']==prior['combined'],'prior')
            table=direct(t,op,2)['preds']
            pred['direct']=table[8:]
            pred['direct_checked']=arbitrate(table,table,labels)['screened']
            if not src:pred['center']=[x[0] for x in t['target'][8:]]
            for a,b,y,r in zip(pred['zero'],pred['vincent'],answers,pred['resolve'],strict=True):
                for key in keys:
                    c=events[key]
                    c['targets']+=1
                    if a is None or b is None:
                        c['neither' if a==b else 'vincent_only' if a is None else 'zero_only']+=1
                    elif a==b:c['shared_right' if y==a else 'shared_wrong']+=1
                    else:
                        c['zero_wins' if y==a else 'vincent_wins']+=1
                        c['unresolved' if r is None else 'resolved_right' if r==y else 'resolved_wrong']+=1
            for policy,p in pred.items():
                wrong=sum(a is not None and a!=b for a,b in zip(p,answers,strict=True))
                held=p.count(None)
                right=len(p)-wrong-held
                value=6*wrong+held
                units[domain][unit][policy]+=value
                for key in keys:
                    groups[key][policy].update(correct=right,wrong=wrong,held=held,loss=value,
                                               inverted_loss=6*right+held)
    checks={}
    for domain,blocks in units.items():
        controls=['combined','zero','vincent','zero_checked','vincent_checked','direct','direct_checked']
        if domain=='grids':controls.append('center')
        total=groups[domain]
        checks[domain]={}
        for policy in ('resolve','screened'):
            margins={}
            for control in controls:
                diff=total[control]['loss']-total[policy]['loss']
                margins[control]=dict(all=diff,worst_drop=min(diff-row[control]+row[policy] for row in blocks.values()))
            checks[domain][policy]=dict(margins=margins,passed=all(min(x.values())>0 for x in margins.values()))
    return dict(results=groups,events=events,checks=checks,unit_loss=units,
                ambiguous_grids=sum(n>0 for *_,n in arc()),digest=fingerprint(data))


if __name__=='__main__':
    print(json.dumps(score(load(sys.argv[1])),indent=2,sort_keys=True))
