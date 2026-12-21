"""Reconstruct the transaction histories and check releases against native records."""
import hashlib,json,sys,subprocess,tempfile
from pathlib import Path
from julius.core import canonical,require,fingerprint
from study12 import JOBS,case,setup
from score12 import ROOT,load,evaluate,MAIN,STRESS
from delay12 import study
from holdout12 import check


def audit(rows,logs):
    index={r['scope']:r for r in rows}
    for scope,name,result in logs:
        r=index[scope]
        d,_,_,law=setup(r['seed'],r['layout'])
        rule,source,bad,early={**MAIN,**STRESS}[name]
        wrong_ref=int(name=='reference')
        codes=[0,rule^bad^wrong_ref,rule^wrong_ref]
        native={}
        for key,code in zip(('original','trial','fresh'),codes):
            h=fingerprint([[x,law(x,code)] for x,y in d['train']+d['audit']])
            entry=r['fits'][h]
            t=entry['native']
            native[key]=[z if z==v and t['audit'] else None for z,v in zip(t['zero'],t['vincent'],strict=True)]
        events=result['events']
        require(len(events)==4 and len(result['heads'])==4,'phase inventory')
        head=fingerprint([scope,d['pool']+d['target']])
        for i,e in enumerate(events):
            require(e[0]==head,'parent receipt')
            head=fingerprint(e)
            require(head==result['heads'][i],'changed event')
        def passes(key,i):
            a=4*i
            mask=(early,int(name=='false_rejection'),int(name=='false_final'))[i]^wrong_ref
            labels=[law(x,rule)^mask for x in d['pool'][a:a+4]]
            require(events[i+1][4]==labels,'audit provenance')
            return native[key][a:a+4]==labels
        first='original' if passes('original',0) else 'trial' if passes('trial',0) else None
        second='trial' if first=='trial' and passes('trial',1) else 'original' if passes('original',1) else None
        third='fresh' if passes('fresh',2) else None
        for i,key in enumerate((first,second,third)):
            require(events[i+1][1]==key,'release state')
            expected=native[key][12:] if key else [None]*8
            require(result['forecasts']['guarded'][i]==expected,'release truth table')


def verify(paths):
    for file in ('SHA256SUMS','freeze12.sha256','followup12.sha256','holdout12.sha256','history/study11/SHA256SUMS'):
        for line in (ROOT/file).read_text().splitlines():
            digest,name=line.split('  ',1)
            if file.startswith('history/') and name=='README.md':name='history/study11/README.md'
            require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name)
    rows=load('live12.gz')
    require(canonical(rows)==canonical(load('reverse12.gz')),'order drift')
    for (s,l),r in zip(JOBS,rows,strict=True):
        require(canonical(case(s,l,r))==canonical(r),'native drift')
    result,traces=evaluate(rows)
    audit(rows,traces)
    require(canonical(result)==canonical(json.loads((ROOT/'summary12.json').read_bytes())),'main score')
    for name in ('traces12.gz','revtraces12.gz'):
        require(canonical(traces)==canonical(load(name)),'trace replay')
    require(canonical(study(rows,traces))==canonical(json.loads((ROOT/'delay12.json').read_bytes())),'timing study')
    fresh=load('fresh12.gz')
    require(canonical(fresh)==canonical(load('revfresh12.gz')),'holdout repeat')
    require(canonical(check(fresh))==canonical(json.loads((ROOT/'holdout12.json').read_bytes())),'publication')
    print('Verified',len(traces),'transactions',result['digest'],flush=True)
    subprocess.run([sys.executable,'-B','-m','unittest','-v'],cwd=ROOT,check=True)
    if paths:
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/'replay.gz'
            subprocess.run([sys.executable,'-B',ROOT/'study12.py',output,*paths],check=True)
            require(canonical(load(output))==canonical(rows),'fresh inference')
            extra=Path(tmp)/'holdout.gz'
            subprocess.run([sys.executable,'-B',ROOT/'holdout12.py',extra,*paths],check=True,stdout=subprocess.DEVNULL)
            require(canonical(load(extra))==canonical(fresh),'fresh holdout')
            print('Fresh Zero and Vincent fits matched',flush=True)
    print('Verified',sys.version.split()[0])

if __name__=='__main__':
    require(len(sys.argv) in (1,3),'both original ZIPs or neither')
    verify(sys.argv[1:])
