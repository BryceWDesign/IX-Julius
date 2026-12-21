"""External source simulator, independent optimizer and scorer."""
from collections import Counter,defaultdict
from functools import lru_cache
from itertools import product
import sys,gzip,json
from pathlib import Path
from julius.core import canonical,require,fingerprint
from julius.inquiry import candidates
from julius.change import run,POLICIES
from study11 import JOBS,FAMILIES
from worlds7 import generate
from score10 import worlds

ROOT=Path(__file__).resolve().parent
CHANNELS=[p for p in product(range(2),repeat=4) if sum(a!=b for a,b in zip(p,p[1:]))<=1]
STRESS=('temporary','omitted','world','copies','independent')


def load(name):
    return json.loads(gzip.decompress((ROOT/name).read_bytes()))


def optima(rows):
    # Plain tuples and outcome partitions, independent of the planner's bit masks.
    models=[(r,p) for p in CHANNELS for r in rows]
    allowed=[q for q in range(6) if all(r[q]!=None for r in rows)]
    start=tuple(range(len(models)))
    @lru_cache(None)
    def cost(ids):
        if not ids:return 0
        targets=[models[i][0][12:] for i in ids]
        flags={len(set(models[i][1]))>1 for i in ids}
        return len(ids)*(sum(None in v or len(set(v))>1 for v in zip(*targets))+4*(len(flags)>1))
    @lru_cache(None)
    def split(ids,t,q):
        bins=[[],[]]
        for i in ids:
            r,p=models[i]
            bins[int(r[q]!=p[t])].append(i)
        return tuple(tuple(b) for b in bins if b)
    @lru_cache(None)
    def best(ids,t):
        if t==4 or not allowed:return cost(ids)
        return min(sum(best(part,t+1) for part in split(ids,t,q)) for q in allowed)
    def schedule(parts,t):
        if t==4 or not allowed:return sum(cost(p) for p in parts)
        return min(schedule([b for p in parts for b in split(p,t,q)],t+1) for q in allowed)
    result=best(start,0),schedule([start],0)
    cost.cache_clear()
    split.cache_clear()
    best.cache_clear()
    return result


class Disagreement(Exception):
    pass


def episode(rows,policy,tree,truth,channel,mode):
    reads=[]
    def ask(i):
        t=len(reads)
        value=truth[i]^channel[t]
        if mode=='world':value=truth[i]^int(t>=2)
        if mode in ('copies','independent'):
            other=value if mode=='copies' else truth[i]
            reads.append([i,value,other])
            if other!=value:raise Disagreement
        else:reads.append([i,value])
        return value
    try:
        out=run(rows,policy,tree,ask)
    except Disagreement:
        out=dict(alarm=None,changed=None,final_inverted=None,answer=[None]*8,remaining=0,
                 trace=[v[:2] for v in reads[:-1]],quarantine=True)
    targets=truth[12:]
    if mode=='world':targets=[1-v for v in targets]
    if mode=='omitted':targets[0]^=1
    actual=int(len(set(channel))>1)
    alarm=out['alarm']
    c=Counter(cases=1,queries=len(reads),readings=sum(len(v)-1 for v in reads),
              correct=0,wrong=0,held=0,changes=actual,stable=1-actual,
              detected=int(actual and alarm is not None),missed=int(actual and alarm is None),
              false_alarm=int(not actual and alarm is not None),
              unknown=int(out['changed'] is None),misclassified=int(out['changed'] not in (None,actual)),
              direction_correct=int(out['final_inverted']==channel[-1]),
              direction_wrong=int(out['final_inverted'] not in (None,channel[-1])),
              direction_unknown=int(out['final_inverted'] is None),quarantine=int('quarantine' in out),
              empty=int(out['remaining']==0))
    if alarm is not None and actual:
        when=next(i+1 for i,v in enumerate(channel) if v!=channel[0])
        if mode=='primary':require(alarm>=when,'premature')
        c['alarm_round_'+str(alarm)]+=1
        c['delay']+=alarm-when
    for a,b in zip(out['answer'],targets,strict=True):
        c['held' if a is None else 'correct' if a==b else 'wrong']+=1
    c['loss']=c['held']+6*c['wrong']+4*c['unknown']+24*c['misclassified']
    if mode in ('copies','independent'):out['panel']=reads
    return out,c


def evaluate(records,reverse=False):
    require([(r['seed'],r['layout']) for r in records]==JOBS,'inventory')
    totals=defaultdict(lambda:defaultdict(Counter))
    traces=[]
    matched=inactive=0
    for rec in (records[::-1] if reverse else records):
        s,l=rec['seed'],rec['layout']
        d,_,oracle=generate(s,l)
        native=rec['native']
        require(native['zero']==[oracle(x,'stable') for x in d['pool']+d['target']],'baseline')
        require(native['audit'] or rec['base']==[None]*20,'audit')
        inactive+=int(all(v is None for v in rec['base'][:6]))
        for family in FAMILIES:
            rows=candidates(d['pool'],d['target'],rec['base'],family)
            trees=rec['trees'][family]
            tasks=list(worlds(d,oracle,family))
            require(len(tasks)==len(rows),'world count')
            loss=Counter()
            for j,truth in enumerate(tasks):
                require(all(x is None or x==y for x,y in zip(rows[j],truth,strict=True)),'target rule')
                trials=[('primary',p) for p in CHANNELS]+[
                    ('temporary',(0,1,0,0)),('omitted',(0,0,0,0)),('world',(0,0,0,0)),
                    ('copies',(0,0,1,1)),('independent',(0,0,1,1))]
                results={}
                for mode,p in trials:
                    key=''.join(map(str,p)) if mode=='primary' else mode
                    results[key]={}
                    for k in (POLICIES[::-1] if reverse else POLICIES):
                        out,c=episode(rows,k,trees[k],truth,p,mode)
                        results[key][k]=out
                        if mode=='primary':
                            if k!='static':
                                require(c['wrong']==c['misclassified']==c['direction_wrong']==0,'model failure')
                                require(c['queries']==(0 if rec['base'][:6]==[None]*6 else 4),'budget')
                            loss[k]+=c['loss']
                        for g in ([s,l,family,key,mode] if mode=='primary' else [mode]):
                            totals[g][k].update(c)
                require(results['0011']==results['world'],'indistinguishable transcript')
                matched+=1
                traces.append([rec['seal'],family,j,results])
            require(optima(rows)==(loss['active'],loss['fixed']),'independent optimum')
    def margin(drop=None):
        def value(k):return totals['primary'][k]['loss']-(totals[drop][k]['loss'] if drop else 0)
        return value('fixed')-value('active')
    gaps={str(s):margin(s) for s in sorted({s for s,l in JOBS})}
    traces.sort(key=lambda r:r[:3])
    return dict(results={k:v for k,v in totals.items() if isinstance(k,str)},matched=matched,
                unsupported_tasks=inactive,trace_digest=fingerprint(traces),leave_out=gaps,
                margin=margin(),passed=min([margin(),*gaps.values()])>0),traces


if __name__=='__main__':
    reverse='--reverse' in sys.argv
    result,traces=evaluate(load('reverse11.gz' if reverse else 'live11.gz'),reverse)
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(traces),mtime=0))
    print(json.dumps(result,indent=2,sort_keys=True))
