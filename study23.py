"""Matched work in the same runtime. Never benchmark archive extraction as inference."""
import json,tempfile,sys,time,os,subprocess
from pathlib import Path
from collections import Counter
from itertools import combinations
from julius.modes import Modes,MODES,REST,create
from julius.runtime import prepare
from julius.core import require,ContractError
from julius.live import parents
from fresh20 import batch
from compare import read
from run20 import process

ROOT=Path(__file__).resolve().parent
CTX=dict(scope='demo',revision='v1',origin='host')


def switch(m,mode):return m.switch(mode,m.status()['anchor'])


def examples():
    for k in ('bits','numbers','grids'):
        r=json.loads((ROOT/('example-'+k+'.json')).read_bytes())
        yield next((n,r) for n,req,_ in batch() if req==r)


def outputs(d):
    return {k:[row[k] for row in d['decisions']] for k in ('julius','combined')}


def interrupt(path):
    m=Modes(path)
    n,r=next(examples())
    m.submit({n:r},lambda _:os._exit(73),m.status()['anchor'],**CTX)


def study():
    counts=Counter()
    d=read(ROOT/'fresh20.gz')
    with tempfile.TemporaryDirectory() as dirname:
        base=Path(dirname)
        for src in MODES:
            for dst in MODES:
                path=base/(src+'-'+dst+'.sqlite3')
                create(path)
                m=Modes(path)
                switch(m,src)
                before=m.status()
                legal=src==dst or REST in (src,dst)
                try:after=switch(m,dst)
                except ContractError:
                    require(not legal and m.status()==before,'wrong refusal')
                    counts['blocked']+=1
                else:
                    require(legal and Modes(path).status()==after and after['mode']==dst,'wrong transition')
                    counts['allowed']+=1
        path=base/'study.sqlite3'
        create(path,160)
        m=Modes(path)
        switch(m,'interactive')
        result=subprocess.run([sys.executable,'-B',Path(__file__).resolve(),'stop',path],timeout=60)
        require(result.returncode==73,'forced exit')
        n,r=next(examples())
        p=m.show(n)
        require(p['phase']=='pending' and p['outputs'] is None,'interrupted')
        switch(m,REST)
        switch(m,'interactive')
        v=m.retry(n,p['anchor'],lambda _:d[n],m.status()['anchor'])[n]
        require(v['outputs']==outputs(d[n]) and v['attempt']==2,'recovery')
        counts['recovered']=1
        switch(m,REST)
        switch(m,'experimental')
        for key,req,truth in batch():
            v=m.submit({key:req},lambda _:d[key],m.status()['anchor'],**CTX)[key]
            require(v==Modes(path).show(key,True) and v['outputs']==outputs(d[key]),'trial drift')
            verdict=m.judge(key,v['anchor'],truth,m.status()['anchor'])
            for policy,score in verdict['scores'].items():
                counts[policy+'_correct']+=score['correct']
                counts[policy+'_wrong']+=score['wrong']
            counts['trial_batches']+=1
            counts['policy_differences']+=v['differences']
        require(m.show(n)['attempt']==2,'trial overwrite')
        switch(m,REST)
        switch(m,'exploratory')
        for key,r in examples():
            known=[x for x,y in r['train']+r['audit']]
            pool=[x for x,y in r['pool']]
            q=m.explore(r['domain'],known,pool,m.status()['anchor'])
            require(q and json.loads(json.dumps(q['input']))==pool[q['index']],'choice')
            counts['questions']+=1
        switch(m,REST)
        switch(m,'consolidation')
        require(m.consolidate(m.status()['anchor'])['complete']==1,'trial contamination')
        switch(m,REST)
        switch(m,'accelerated')
        for key,req,_ in batch():
            if key==n:continue
            v=m.submit({key:req},lambda _:d[key],m.status()['anchor'],**CTX)[key]
            require(v['outputs']==outputs(d[key]),'primary drift')
        switch(m,REST)
        switch(m,'consolidation')
        summary=m.consolidate(m.status()['anchor'])
        require(summary['answers']==316 and summary['complete']==72,'consolidation')
        counts.update(main_batches=summary['complete'],answers=summary['answers'])
    return counts


def live(paths):
    d=read(ROOT/'fresh20.gz')
    rows=[]
    with parents(paths) as roots,tempfile.TemporaryDirectory() as tmp:
        for j,pair in enumerate(list(combinations(list(examples()),2))*2):
            times={}
            for mode in (('interactive','accelerated') if j%2==0 else ('accelerated','interactive')):
                path=Path(tmp)/(str(j)+mode+'.sqlite3')
                create(path)
                m=Modes(path)
                switch(m,mode)
                def infer(r):return process(r,roots)
                start=time.perf_counter()
                got={}
                chunks=[pair] if mode=='accelerated' else [[x] for x in pair]
                for chunk in chunks:
                    got.update(m.submit(dict(chunk),infer,m.status()['anchor'],**CTX))
                times[mode]=round(time.perf_counter()-start,6)
                for k,_ in pair:
                    require(got[k]['outputs']==outputs(d[k]) and got[k]==Modes(path).show(k),'live mismatch')
            rows.append(dict(pair=[n for n,r in pair],seconds=times))
    return rows


if __name__=='__main__':
    if sys.argv[1:2]==['stop']:interrupt(sys.argv[2])
    else:print(json.dumps(live(sys.argv[1:]) if len(sys.argv)>1 else study(),indent=2,sort_keys=True))
