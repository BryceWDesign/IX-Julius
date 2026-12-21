"""Rebuild causal decisions separately from native target scoring."""
from collections import Counter,defaultdict
from pathlib import Path
import gzip,json,sys
from julius.core import require,canonical,fingerprint
from julius.adapt import Selector,compile_path,BUDGET
from score13 import votes
from study15 import MODES,ARMS
from worlds15 import SEEDS,suite,order,ORDER

ROOT=Path(__file__).resolve().parent
CONTROLS=('direct','single','reuse','raw','tree')


def load(name):
    return json.loads(gzip.decompress((ROOT/name).read_bytes()))


def score(rows):
    require([(r['seed'],r['shuffled']) for r in rows]==[(s,b) for s in SEEDS for b in (False,True)],'inventory')
    totals=defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
    behavior=defaultdict(lambda:defaultdict(Counter))
    for r in rows:
        s,b=r['seed'],r['shuffled']
        group='shuffled' if b else 'ordered'
        agents={k:Selector(k) for k in MODES}
        units=suite(s)
        hidden=set(units[0][1]['target'])
        require(len(hidden)==16,'reserve')
        for j,trial in zip(order(s,b),r['log'],strict=True):
            require(j==trial['index'],'episode order')
            cohorts,task,labels,feature=units[j]
            require(set(task['target'])==hidden and all(not hidden.intersection(x for x,y in t)
                    for t in cohorts+[task['train']+task['audit']]),'label leak')
            decisions={k:agents[k].decide(cohorts) for k in MODES}
            require(canonical(decisions)==canonical(trial['decisions']) and
                    fingerprint(decisions)==trial['seal'],'selection drift')
            groups=[group,group+'_'+ORDER[j],(group,s)]
            for k,d in decisions.items():
                path=d['selected']
                mapping=compile_path(path)
                found=any(len({x[i]^v for x,v in zip(mapping,feature,strict=True)})==1 for i in range(6))
                require(d['work']<=BUDGET,'budget')
                for g in groups[:2]:
                    cnt=behavior[g][k]
                    cnt[d['action']]+=1
                    cnt['depth_'+str(len(path))]+=1
                    cnt['recovered']+=found
                    cnt['work']+=d['work']
                    cnt['peak']=max(cnt['peak'],d['work'])
            res=trial['results']
            require(set(res)==set(ARMS) and res['adaptive']==res['compiled'],'arms')
            same={():res['raw']}
            for k,d in decisions.items():
                require(same.setdefault(d['selected'],res[k])==res[k],'equal path drift')
            for k,result in res.items():
                for reader,values in votes(result).items():
                    c=Counter(correct=0,wrong=0,held=0)
                    for x,y in zip(values,labels,strict=True):
                        c['held' if x is None else 'correct' if x==y else 'wrong']+=1
                    c['loss']=6*c['wrong']+c['held']
                    for g in groups:totals[g][reader][k].update(c)
    def check(g,omit=None):
        def loss(k):
            return totals[g]['combined'][k]['loss']-(totals[g,omit]['combined'][k]['loss'] if omit else 0)
        gaps={k:loss(k)-loss('adaptive') for k in CONTROLS+('last',)}
        return dict(gaps=gaps,passed=all(gaps[k]>0 for k in CONTROLS))
    checks={}
    for g in ('ordered','shuffled'):
        checks[g]={str(s):check(g,s) for s in SEEDS}
        checks[g]['all']=check(g)
    return dict(totals={k:v for k,v in totals.items() if isinstance(k,str)},behavior=behavior,
                checks=checks,passed=all(t['passed'] for t in checks['ordered'].values()),digest=fingerprint(rows))


if __name__=='__main__':print(json.dumps(score(load(sys.argv[1])),indent=2,sort_keys=True))
