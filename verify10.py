"""Offline decision and optimality reconstruction. Optional parent re-execution."""
import hashlib,json,sys,subprocess,tempfile
from pathlib import Path
from julius.core import canonical,require
from study10 import JOBS,case
from score10 import ROOT,load,score
from follow10 import follow


def verify(paths):
    for file in ['SHA256SUMS','freeze10.sha256','followup10.sha256','history/study9/SHA256SUMS']:
        for line in (ROOT/file).read_text().splitlines():
            digest,name=line.split('  ',1)
            if file.startswith('history/') and name=='README.md':name='history/study9/README.md'
            require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name)
    rows=load('live10.gz')
    require(canonical(rows)==canonical(load('reverse10.gz')),'order drift')
    for (s,l),r in zip(JOBS,rows,strict=True):
        require(canonical(case(s,l,r))==canonical(r),'tree drift')
    result,traces=score(rows)
    require(canonical(result)==canonical(json.loads((ROOT/'summary10.json').read_bytes())),'main score')
    for name in ('traces10.gz','revtraces10.gz'):
        require(canonical(traces)==canonical(load(name)),'trace replay')
    extra=load('follow10.gz')
    require(canonical(extra)==canonical(load('revfollow10.gz')),'sensitivity repeat')
    require(canonical(follow(extra[0]))==canonical(extra[1]),'sensitivity replay')
    require(canonical(extra[1]['scores'])==canonical(json.loads((ROOT/'follow10.json').read_bytes())),'sensitivity scores')
    print('Verified decisions and optima',result['trace_digest'],flush=True)
    subprocess.run([sys.executable,'-B','-m','unittest','-v'],cwd=ROOT,check=True)
    if paths:
        with tempfile.TemporaryDirectory() as tmp:
            for script,expected in [('study10.py',rows),('follow10.py',extra)]:
                output=Path(tmp)/(script+'.gz')
                subprocess.run([sys.executable,'-B',ROOT/script,output,*paths],check=True,stdout=subprocess.DEVNULL)
                require(canonical(load(output))==canonical(expected),'fresh inference')
                print('Fresh match',script,flush=True)
    print('Verified',sys.version.split()[0])

if __name__=='__main__':
    require(len(sys.argv) in (1,3),'both original ZIPs or neither')
    verify(sys.argv[1:])
