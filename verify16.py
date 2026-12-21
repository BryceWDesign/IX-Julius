"""Replay selection, verify recorded programs, and optionally repeat native inference."""
import sys,hashlib,json,tempfile,subprocess
from pathlib import Path
from julius.core import canonical,require
from julius.reconstruct import DOMAIN
from worlds16 import suite
from score16 import ROOT,score,load
from fresh16 import score as follow


def audit(rows):
    checked=0
    for r in rows:
        if r['kind']!='novel':continue
        _,tasks,truth=suite(r['seed'],'novel')
        feature,*laws=truth()
        op=r['decision']['op']
        require(op is not None and not r['decision']['base']['selected'],'main path')
        for x,v in zip(DOMAIN,feature,strict=True):
            address=int(''.join(str(x[i]) for i in op['cols']),2)
            require(op['bits'][address]==v,'operation truth')
        for record,t,y in zip(r['tasks'][:2],tasks[:2],laws[:2],strict=True):
            z=record['zero']['extended']
            if not z['admitted']:
                require(all(p is None for p in z['preds']),'inactive answer')
                continue
            p=z['program']
            require(p['kind']=='table' and len(p['features'])<=2,'readout')
            table={tuple(k):v for k,v in p['rows']}
            outputs={}
            for x,v in zip(DOMAIN,feature,strict=True):
                inputs=x+(v,0,0)
                outputs[x]=table[tuple(inputs[3*i+j] for _,i,j in p['features'])]
            require(list(outputs.values())==y,'full domain')
            require([outputs[x] for x in t['target']]==z['preds'],'target mismatch')
            checked+=1
    require(checked==31,'fit count')
    print('Full domain matches',checked,flush=True)


def verify(paths):
    for f in ('SHA256SUMS','freeze16.sha256','followup16.sha256','history/study15/SHA256SUMS'):
        for line in (ROOT/f).read_text().splitlines():
            digest,name=line.split('  ',1)
            if f.startswith('history/') and name=='README.md':name='history/study15/README.md'
            require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name)
    main=load('live16.gz')
    extra=load('fresh16.gz')
    require(canonical(main)==canonical(load('reverse16.gz')[::-1]),'primary repeat')
    require(canonical(extra)==canonical(load('revfresh16.gz')),'followup repeat')
    audit(main)
    for data,name,fn in [(main,'summary16',score),(extra,'fresh16',follow)]:
        require(canonical(fn(data))==canonical(json.loads((ROOT/(name+'.json')).read_bytes())),name)
        print('Verified',name,flush=True)
    subprocess.run([sys.executable,'-B','-m','unittest','-v'],cwd=ROOT,check=True)
    if paths:
        with tempfile.TemporaryDirectory() as tmp:
            for script,expected in [('study16.py',main),('fresh16.py',extra)]:
                output=Path(tmp)/(script+'.gz')
                subprocess.run([sys.executable,'-B',ROOT/script,output,*paths],check=True,stdout=subprocess.DEVNULL)
                require(canonical(load(output))==canonical(expected),'native drift')
                print('Fresh native match',script,flush=True)
    print('Verified',sys.version.split()[0])

if __name__=='__main__':
    require(len(sys.argv) in (1,3),'supply both parent ZIPs or neither')
    verify(sys.argv[1:])
