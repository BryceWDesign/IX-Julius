"""Rebuild all schedules, response traces, independent optima and reference checks."""
import hashlib,json,sys,subprocess,tempfile
from pathlib import Path
from julius.core import canonical,require
from study11 import JOBS,case
from score11 import ROOT,load,evaluate
from reference11 import study


def verify(paths):
    for file in ('SHA256SUMS','freeze11.sha256','followup11.sha256','history/study10/SHA256SUMS'):
        for line in (ROOT/file).read_text().splitlines():
            digest,name=line.split('  ',1)
            if file.startswith('history/') and name=='README.md':name='history/study10/README.md'
            require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name)
    rows=load('live11.gz')
    require(canonical(rows)==canonical(load('reverse11.gz')),'order drift')
    for (s,l),r in zip(JOBS,rows,strict=True):
        require(canonical(case(s,l,r))==canonical(r),'schedule drift')
    result,traces=evaluate(rows)
    require(canonical(result)==canonical(json.loads((ROOT/'summary11.json').read_bytes())),'main score')
    for name in ('traces11.gz','revtraces11.gz'):
        require(canonical(traces)==canonical(load(name)),'trace replay')
    extra=load('ref11.gz')
    require(canonical(extra)==canonical(load('revref11.gz')),'reference repeat')
    require(canonical(study(extra[0]))==canonical(extra[1]),'reference replay')
    require(canonical(extra[1]['results'])==canonical(json.loads((ROOT/'ref11.json').read_bytes())),'reference scores')
    print('Verified schedules and traces',result['trace_digest'],flush=True)
    subprocess.run([sys.executable,'-B','-m','unittest','-v'],cwd=ROOT,check=True)
    if paths:
        with tempfile.TemporaryDirectory() as tmp:
            for script,expected in [('study11.py',rows),('reference11.py',extra)]:
                output=Path(tmp)/(script+'.gz')
                subprocess.run([sys.executable,'-B',ROOT/script,output,*paths],check=True,stdout=subprocess.DEVNULL)
                require(canonical(load(output))==canonical(expected),'fresh inference')
                print('Fresh match',script,flush=True)
    print('Verified',sys.version.split()[0])

if __name__=='__main__':
    require(len(sys.argv) in (1,3),'both original ZIPs or neither')
    verify(sys.argv[1:])
