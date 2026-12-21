"""Replay selection, verify recorded programs, and optionally repeat native inference."""
import sys,hashlib,json,tempfile,subprocess
from pathlib import Path
from julius.core import canonical,require
from julius.screen import inconsistency
from julius.adapt import compile_path
from worlds15 import suite
from score15 import ROOT,score,load
from fresh15 import score as follow
from screen15 import score as screened


def audit(rows):
    for r in rows:
        units=suite(r['seed'])
        for trial in r['log']:
            data=units[trial['index']][0]
            for name,d in trial['decisions'].items():
                path=tuple(map(tuple,d['selected']))
                require(len(compile_path(path))==64,'domain')
                if d['action']!='fallback':
                    require(not any(inconsistency(t,path) for t in data),'inexact stored program')
                require(d['work']==len(d['before'])+331*len(d['scans']),'accounting')
                if name=='direct':require(not d['before'] and not d['after'],'direct history')


def verify(paths):
    for f in ('SHA256SUMS','freeze15.sha256','followup15.sha256','screen15.sha256','history/study14/SHA256SUMS'):
        for line in (ROOT/f).read_text().splitlines():
            digest,name=line.split('  ',1)
            if f.startswith('history/') and name=='README.md':name='history/study14/README.md'
            require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name)
    main=load('live15.gz')
    extra=load('fresh15.gz')
    require(canonical(main)==canonical(load('reverse15.gz')),'primary repeat')
    require(canonical(extra)==canonical(load('revfresh15.gz')),'followup repeat')
    audit(main)
    for data,name,fn in [(main,'summary15',score),(extra,'fresh15',follow),(extra,'screen15',screened)]:
        require(canonical(fn(data))==canonical(json.loads((ROOT/(name+'.json')).read_bytes())),name)
        print('Verified',name,flush=True)
    subprocess.run([sys.executable,'-B','-m','unittest','-v'],cwd=ROOT,check=True)
    if paths:
        with tempfile.TemporaryDirectory() as tmp:
            for script,expected in [('study15.py',main),('fresh15.py',extra)]:
                output=Path(tmp)/(script+'.gz')
                subprocess.run([sys.executable,'-B',ROOT/script,output,*paths],check=True,stdout=subprocess.DEVNULL)
                require(canonical(load(output))==canonical(expected),'native drift')
                print('Fresh native match',script,flush=True)
    print('Verified',sys.version.split()[0])

if __name__=='__main__':
    require(len(sys.argv) in (1,3),'supply both parent ZIPs or neither')
    verify(sys.argv[1:])
