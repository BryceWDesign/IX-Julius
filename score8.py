"""Host-only scoring. Select archived native responses by revealed probe labels."""
from collections import Counter,defaultdict
from pathlib import Path
import json,gzip
from julius.core import canonical,require
from worlds7 import generate,WORLDS
from study8 import JOBS,branches

ROOT=Path(__file__).resolve().parent
ARMS=('repeat','rotate','cache','shared')
STRESS=('reversal','recovery')

def load(name):
    return json.loads(gzip.decompress((ROOT/name).read_bytes()))

def score(rows):
    require([(r['seed'],r['layout']) for r in rows]==JOBS,'case inventory')
    groups=defaultdict(lambda:defaultdict(Counter))
    claims=0
    for r in rows:
        s,l=r['seed'],r['layout']
        d,_,truth=generate(s,l)
        a,b=map(tuple,r['plan'])
        require(a!=b and {a,b}<=set(d['pool']),'probe scope')
        def weight(x):
            return sum(2**(6-sum(u!=v for u,v in zip(x,y))) for y in d['target'])
        require(b==max((x for x in d['pool'] if x!=a),key=weight),'distance policy')
        baseline=[truth(x,'stable') for x in d['target']]
        for name,indices,values in branches():
            entry=r['records'][name]
            claims+=entry['claims']
            t=entry['report']
            blocked=False
            for i,y,(pred,stop) in zip(indices,values,t['checks'],strict=True):
                expected=truth((a,b)[i],'stable')
                if not blocked:require(pred==expected,'monitor expectation')
                blocked=blocked or y!=expected
                require(stop==blocked,'native quarantine')
            require(t['zero']==([None]*8 if blocked else baseline),'Zero post state')
            require(t['audit'] or t['vincent']==[None]*8,'failed audit released')
            require(entry['roots']==44+len(indices),'evidence count')
            require(entry['final']==[z if z==v else None for z,v in zip(t['zero'],t['vincent'],strict=True)],'vote')
        for world in (*WORLDS,*STRESS):
            def label(x,phase):
                if world in WORLDS:return truth(x,world)
                return truth(x,'stable')^int((world=='recovery')==(phase==1))
            old='a'+str(label(a,1))
            current='b'+str(label(b,2))
            keys=dict(repeat='a'+str(label(a,2)),rotate=current,cache=old,shared=old+current)
            # A declared reset discards all old probe evidence. Its result is
            # the already measured second-only branch, conditional on fixed calibration.
            if world in STRESS:keys['reset']=current
            for arm,key in keys.items():
                entry=r['records'][key]
                c=Counter(probes=1 if arm=='cache' else 2,active_roots=entry['roots'],
                          correct=0,wrong=0,held=0)
                for x,p in zip(d['target'],entry['final'],strict=True):
                    c['held' if p is None else 'correct' if p==label(x,2) else 'wrong']+=1
                c['loss']=6*c['wrong']+c['held']+0.25*c['probes']
                for g in ([world,s,l,'primary'] if world in WORLDS else [world]):
                    groups[g][arm].update(c)
    def compare(drop=None):
        def value(k,m):
            return groups['primary'][k][m]-(groups[drop][k][m] if drop is not None else 0)
        return dict(margin=min(value(k,'loss') for k in ARMS[:2])-value('shared','loss'),
                    additional_errors=value('shared','wrong')-min(value(k,'wrong') for k in ARMS[:2]))
    checks={str(s):compare(s) for s in sorted(set(s for s,l in JOBS))}
    checks['all']=compare()
    return dict(results={g:v for g,v in groups.items() if isinstance(g,str)},checks=checks,
                passed=all(c['margin']>0 and c['additional_errors']<=0 for c in checks.values()),
                claims_retired=claims,branches=sum(len(r['records']) for r in rows))

if __name__=='__main__':
    print(json.dumps(score(load('live8.gz')),sort_keys=True,indent=2))
