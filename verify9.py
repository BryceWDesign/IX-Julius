"""Reconstruct every decision, optional fresh native re-execution."""
import hashlib,json,sys,subprocess,tempfile
from pathlib import Path
from julius.core import canonical,require
from score9 import JOBS,ROOT,load,score
from study9 import case
from stress9 import run


def verify(paths):
    for f in ['SHA256SUMS','freeze9.sha256','followup9.sha256','history/study8/SHA256SUMS']:
        for line in (ROOT/f).read_text().splitlines():
            h,name=line.split('  ',1)
            if f.startswith('history/') and name=='README.md':name='history/study8/README.md'
            require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==h,name)
    rows=load('live9.gz')
    require(canonical(rows)==canonical(load('reverse9.gz')),'order drift')
    for (s,l),r in zip(JOBS,rows,strict=True):
        require(canonical(case(s,l,r))==canonical(r),'branch replay')
    result,records=score(rows)
    for f in ('receipts9.gz','revreceipts9.gz'):
        require(canonical(records)==canonical(load(f)),'receipt drift')
    require(canonical(result)==canonical(json.loads((ROOT/'summary9.json').read_bytes())),'scores')
    require(canonical(run())==canonical(json.loads((ROOT/'stress9.json').read_bytes())),'sensitivity')
    print('Verified receipts',result['receipts'],flush=True)
    subprocess.run([sys.executable,'-B','-m','unittest','-v'],cwd=ROOT,check=True)
    if paths:
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'fresh.gz'
            subprocess.run([sys.executable,'-B',ROOT/'study9.py',dest,*paths],check=True)
            require(canonical(load(dest))==canonical(rows),'native drift')
            print('Fresh Zero and Vincent outputs matched.')
    print('Verified',sys.version.split()[0])

if __name__=='__main__':
    require(len(sys.argv) in (1,3),'both original ZIPs or neither')
    verify(sys.argv[1:])
