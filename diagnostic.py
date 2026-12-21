"""Host-owned matched intervention. No target answer is sent to a worker."""
import json,itertools,random,subprocess,sys,tempfile,threading
from collections import Counter,defaultdict
from pathlib import Path
from julius.live import parents,ROOT
from julius.core import require

def generate(seed):
    rng=random.Random(seed)
    rows=list(itertools.product(range(2),repeat=6))
    rng.shuffle(rows)
    triple=rng.sample(range(6),3)
    code=tuple(rng.randrange(2) for _ in triple)
    hidden=[x for x in rows if tuple(x[i] for i in triple)==code]
    other=[x for x in rows if x not in hidden]
    pool=other[44:54]+hidden[:2]
    targets=other[54:]+hidden[2:]
    rng.shuffle(pool)
    rng.shuffle(targets)
    def law(x):return x[0]^x[1]^x[3]
    def pairs(rows):return [[x,law(x)] for x in rows]
    common=dict(train=pairs(other[:40]),audit=pairs(other[40:44]),pool=pool,target=targets)
    source=sorted(itertools.product(range(2),repeat=3),key=lambda x:x[2])
    prior=[[x,x[0]^x[1]] for x in source]
    def truth(x,world):
        return law(x)^int((world=='region' and x in hidden) or (world=='isolated' and x==targets[0]))
    return common,dict(source=prior[:6],validation=prior[6:]),truth

def trial(seed,paths):
    common,prior,truth=generate(seed)
    def command(arm):
        return [sys.executable,'-B','-S','-I',ROOT/'interaction.py',arm,paths[arm]]
    with tempfile.TemporaryDirectory() as tmp:
        v=json.loads(subprocess.check_output(command('vincent'),input=json.dumps(common),text=True,cwd=tmp,timeout=60))
        pick=v['coverage_probe']
        probes=dict(shuffled=common['pool'][0],vincent=tuple(pick['x']) if pick else common['pool'][0])
        results=[]
        with subprocess.Popen(command('zero'),stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,cwd=tmp) as p:
            timer=threading.Timer(60,p.kill)
            timer.start()
            def exchange(data):
                p.stdin.write(json.dumps(data)+'\n')
                p.stdin.flush()
                return json.loads(p.stdout.readline())
            try:
                pre=exchange(dict(common,**prior))
                for world in ['stable','region','isolated']:
                    for policy,x in probes.items():
                        require(x in common['pool'],'probe')
                        y=truth(x,world)
                        post=exchange([x,y])
                        labels=[truth(t,world) for t in common['target']]
                        results.append(dict(world=world,policy=policy,x=x,y=y,labels=labels,**post))
                require(p.wait(timeout=10)==0,'worker failed')
            finally:
                timer.cancel()
                if p.poll() is None:p.kill()
    return dict(seed=seed,vincent=v,zero=pre,results=results)

def score(rows):
    out=defaultdict(Counter)
    require([r['seed'] for r in rows]==list(range(51001,51017)),'seeds')
    for r in rows:
        c,_,truth=generate(r['seed'])
        pre=r['zero']
        require(pre['pre']==[truth(x,'stable') for x in c['target']],'pre')
        require(len(r['results'])==6,'cases')
        for a in r['results']:
            w=a['world']
            choice=r['vincent']['coverage_probe']
            expected=tuple(choice['x']) if choice and a['policy']=='vincent' else c['pool'][0]
            require(tuple(a['x'])==expected and a['y']==truth(expected,w),'feedback')
            require(a['labels']==[truth(x,w) for x in c['target']],'target truth')
            require(a['blocked']==(a['probe_prediction']!=a['y']),'monitor')
            require(a['post']==([None]*8 if a['blocked'] else pre['pre']),'withdrawal')
            t=out[w+'_'+a['policy']]
            t['blocked']+=int(a['blocked'])
            t.update('held' if x is None else 'correct' if x==y else 'wrong' for x,y in zip(a['post'],a['labels']))
    return dict(totals=out,fallbacks=sum(not r['vincent']['coverage_probe'] for r in rows),
                cold_admissions=sum(r['zero']['cold_admitted'] for r in rows))

if __name__=='__main__':
    with parents(sys.argv[1:]) as paths:rows=[trial(seed,paths) for seed in range(51001,51017)]
    print(json.dumps(dict(summary=score(rows),rows=rows),sort_keys=True,indent=2))
