import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from julius.core import canonical,require
from score16 import load,ROOT
from score18 import score
from fresh18 import report
from worlds18 import make


def audit(logs):
    histories={}
    for row in logs:
        s,law,mode,method,trace,path=(row[k] for k in ("seed","law","mode","method","trace","path"))
        _,_,outer,hidden,test,label=make(s)
        pool=set(outer+(hidden if mode=='open' else []))
        require(len(trace)==4 and len(path)==5,'budget')
        prefix=[]
        for j,(x,y,change,n) in enumerate(trace):
            x=tuple(x)
            key=(s,mode,method,tuple(prefix))
            require(histories.setdefault(key,(x,path[j]))==(x,path[j]),'future information')
            require(x in pool and x not in test and label(x,law)==y,'probe')
            pool.remove(x)
            prefix.append((x,y))
            require(change==int(label(x,'stable')!=y),'detection')
        for joint,direct in path:
            require(joint==direct,'parent comparison')
            if mode=='blocked':require(joint==[None]*12,'inaccessible')
            if law!='parity':
                require(all(y is None or y==label(x,law) for x,y in zip(test,joint,strict=True)),'in-class')


def verify(paths):
    for f in ('SHA256SUMS','freeze18.sha256','policy18.sha256','followup18.sha256','history/study17/SHA256SUMS'):
        for line in (ROOT/f).read_text().splitlines():
            digest,name=line.split('  ',1)
            if f.startswith('history/') and name=='README.md':name='history/study17/README.md'
            require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name)
    main=load('live18.gz')
    fresh=load('fresh18.gz')
    require(canonical(main)==canonical(load('reverse18.gz')),'main order')
    require(canonical(fresh)==canonical(load('revfresh18.gz')),'fresh order')
    result,logs=score(main)
    require(canonical(logs)==canonical(load('traces18.gz')),'primary traces')
    audit(logs)
    follow,extra=report(fresh[0])
    require(canonical(extra)==canonical(fresh[1]),'fresh traces')
    require(all(x[-1]==x[-2] for x in extra),'direct')
    for name,r in [('summary18',result),('fresh18',follow)]:
        require(canonical(r)==canonical(json.loads((ROOT/(name+'.json')).read_bytes())),name)
        print('Verified',name,flush=True)
    subprocess.run([sys.executable,'-B','-m','unittest','-v'],cwd=ROOT,check=True)
    if paths:
        with tempfile.TemporaryDirectory() as tmp:
            for script,expected in [('native18',main),('fresh18',fresh)]:
                output=Path(tmp)/(script+'.gz')
                subprocess.run([sys.executable,'-B',ROOT/(script+'.py'),output,*paths],
                               check=True,stdout=subprocess.DEVNULL)
                require(canonical(load(output))==canonical(expected),'native mismatch')
                print('Fresh native match',script,flush=True)
    print('Verified',sys.version.split()[0])


if __name__=='__main__':
    require(len(sys.argv) in (1,3),'supply both parent archives or neither')
    verify(sys.argv[1:])
