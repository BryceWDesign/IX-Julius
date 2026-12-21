"""Verify frozen sources, reconstruct scores and optionally repeat all native calls."""
import hashlib,sys,subprocess,json,tempfile
from pathlib import Path
from collections import Counter
from julius.core import require,canonical
from score16 import ROOT,load
from study17 import jobs
from score17 import score
import blind17,dense17


def audit(data,summary):
    totals=Counter()
    for name,src,cases,_ in jobs():
        domain='synthetic' if src else 'grids'
        for row,(_,labels,answers) in zip(data[name]['rows'],cases,strict=True):
            z,v=[row[k]['preds'] for k in ('z','v')]
            def eligible(p):
                hits=sum(a==b for a,b in zip(p[:8],labels))
                return hits>=2 and hits+p[:8].count(None)==8
            for i,y in enumerate(answers,8):
                raw={p[i] for p in (z,v) if p[i]!=None}
                approved={p[i] for p in (z,v) if p[i]!=None and eligible(p)}
                for key,choices in [('combined',raw),('screened',approved),
                                    ('resolve',approved if len(raw)==2 else raw)]:
                    totals[domain,key]+=1 if len(choices)!=1 else 6*int(y not in choices)
    for (domain,key),loss in totals.items():
        require(summary['results'][domain][key]['loss']==loss,'independent cost')


def verify(paths):
    for f in ('SHA256SUMS','freeze17.sha256','followup17.sha256','dense17.sha256','history/study16/SHA256SUMS'):
        for line in (ROOT/f).read_text().splitlines():
            digest,name=line.split('  ',1)
            if f.startswith('history/') and name=='README.md':name='history/study16/README.md'
            require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name)
    studies=[('study17','live17','reverse17','summary17',score),
             ('blind17','blind17','revblind17','blind17',blind17.report),
             ('dense17','dense17','revdense17','dense17',dense17.report)]
    for script,raw,reverse,out,fn in studies:
        data=load(raw+'.gz')
        require(canonical(data)==canonical(load(reverse+'.gz')),'reverse')
        summary=fn(data)
        require(canonical(summary)==canonical(json.loads((ROOT/(out+'.json')).read_bytes())),out)
        if fn is score:audit(data,summary)
        print('Verified',out,flush=True)
    subprocess.run([sys.executable,'-B','-m','unittest','-v'],cwd=ROOT,check=True)
    if paths:
        with tempfile.TemporaryDirectory() as tmp:
            for script,raw,*_ in studies:
                output=Path(tmp)/(script+'.gz')
                subprocess.run([sys.executable,'-B',ROOT/(script+'.py'),output,*paths],
                               check=True,stdout=subprocess.DEVNULL)
                require(canonical(load(output))==canonical(load(raw+'.gz')),'native mismatch')
                print('Fresh native match',script,flush=True)
    print('Verified',sys.version.split()[0])


if __name__=='__main__':
    require(len(sys.argv) in (1,3),'supply both parent archives or neither')
    verify(sys.argv[1:])
