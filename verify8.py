"""Check graph replay, archived native outputs and optional fresh parent execution."""
import sys,hashlib,tempfile,subprocess,json
from pathlib import Path
from julius.core import require,canonical,fingerprint
from score8 import ROOT,load,score,JOBS
from study8 import case
from reset8 import reset


def verify(paths):
    for name in ('SHA256SUMS','freeze8.sha256','history/study7/SHA256SUMS'):
        for line in (ROOT/name).read_text().splitlines():
            digest,path=line.split('  ',1)
            if name.startswith('history/') and path=='README.md':path='history/study7/'+path
            require(hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path)
    rows=load('live8.gz')
    resets=load('reset8.gz')
    require(rows==load('reverse8.gz') and resets==load('resetrev8.gz'),'order drift')
    for (s,l),row,r in zip(JOBS,rows,resets,strict=True):
        require(canonical(case(s,l,row))==canonical(row),'branch replay')
        require(reset(row,False,r)==r,'version replay')
    summary=score(rows)
    require(canonical(summary)==canonical(json.loads((ROOT/'summary8.json').read_bytes())),'score drift')
    print('Memory replay',fingerprint(rows),summary['branches'],'branches',len(resets)*2,'resets',flush=True)
    subprocess.run([sys.executable,'-B','-m','unittest','-v'],cwd=ROOT,check=True)
    if paths:
        with tempfile.TemporaryDirectory() as tmp:
            for script,expected in [('study8.py',rows),('reset8.py',resets)]:
                output=Path(tmp)/(script+'.gz')
                subprocess.run([sys.executable,'-B',ROOT/script,output,*paths],check=True)
                require(canonical(load(output))==canonical(expected),'native drift')
                print('Native match',script,flush=True)
    print('Verified',sys.version.split()[0])

if __name__=='__main__':
    require(len(sys.argv) in (1,3),'supply both parent ZIPs or neither')
    verify(sys.argv[1:])
