import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from julius.core import canonical,require
from score16 import load,ROOT
from score19 import evaluate
from fresh19 import report
from worlds19 import make


def audit(logs):
    prefixes={}
    for row in logs:
        s,law,mode=row['seed'],row['law'],row['mode']
        _,_,ordinary,hidden,test,label=make(s)
        pool=set(ordinary+(hidden if mode=='open' else []))
        for method,trace in row['traces'].items():
            prior=[]
            veto=False
            for i,entry in enumerate(list(row['initial'])+trace):
                x,y=entry[:2] if i<3 else (entry['x'],entry['y'])
                require(x in pool and x not in test and label(x,law)==y,'probe')
                key=(s,mode,method,tuple(prior))
                decision=(x,None if i<3 else (entry['expected_flip'],row['draft']))
                require(prefixes.setdefault(key,decision)==decision,'future information')
                prior.append((x,y))
                if i>=3 and method in ('challenge','region','random'):
                    expected=entry['expected_flip']
                    veto=veto or (expected is not None and expected!=(y^label(x,'stable')))
                    require(veto==entry['veto'],'veto')
                    require(entry['pred']==([None]*8 if veto else row['draft']),'frozen')
                if mode=='blocked' and i>=3:require(entry['pred']==[None]*8,'blocked')
            require(len(set(x for x,y in prior))==len(prior)==6,'budget')


def audit_extra(logs):
    for seed,name,initial,h,runs,p in logs:
        _,_,outer,inner,test,label=make(seed)
        for last in h[2:]:
            calls=[(x,y) for x,y,*_ in initial]+h[:2]+[last]
            require(len(set(x for x,y in calls))==len(calls)==6,'budget')
            require(all(x in outer+inner and x not in test and label(x,name)==y for x,y in calls),'label')
        require(p['confirm'] in (p['five'],[None]*8),'confirmation')


def verify(paths):
    for f in ('SHA256SUMS','freeze19.sha256','policy19.sha256','followup19.sha256','history/study18/SHA256SUMS'):
        for line in (ROOT/f).read_text().splitlines():
            digest,name=line.split('  ',1)
            if f.startswith('history/') and name=='README.md':name='history/study18/README.md'
            require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name)
    main=load('live19.gz')
    fresh=load('fresh19.gz')
    require(canonical(main)==canonical(load('reverse19.gz')),'main order')
    require(canonical(fresh)==canonical(load('revfresh19.gz')),'fresh order')
    result,logs=evaluate(main)
    for name in ('traces19.gz','revtraces19.gz'):
        require(canonical(logs)==canonical(load(name)),'primary traces')
    audit(logs)
    follow,extra=report(fresh[0])
    require(canonical(extra)==canonical(fresh[1]),'fresh traces')
    audit_extra(extra)
    for name,r in [('summary19',result),('fresh19',follow)]:
        require(canonical(r)==canonical(json.loads((ROOT/(name+'.json')).read_bytes())),name)
        print('Verified',name,flush=True)
    subprocess.run([sys.executable,'-B','-m','unittest','-v'],cwd=ROOT,check=True)
    if paths:
        with tempfile.TemporaryDirectory() as tmp:
            for script,expected in [('native19',main),('fresh19',fresh)]:
                output=Path(tmp)/(script+'.gz')
                subprocess.run([sys.executable,'-B',ROOT/(script+'.py'),output,*paths],
                               check=True,stdout=subprocess.DEVNULL)
                require(canonical(load(output))==canonical(expected),'native mismatch')
                print('Fresh native match',script,flush=True)
    print('Verified',sys.version.split()[0])


if __name__=='__main__':
    require(len(sys.argv) in (1,3),'supply both parent archives or neither')
    verify(sys.argv[1:])
