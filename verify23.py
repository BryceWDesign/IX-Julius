"""Replay previous checks and test persistent mode behavior."""
import hashlib,json,sys
from study23 import ROOT,study,live
from verify22 import verify as previous
from julius.core import canonical,require


def verify(paths):
    require(len(paths) in (0,2),'supply both pinned parent archives or neither')
    old=ROOT/'history/study22'
    for line in (old/'SHA256SUMS').read_text(encoding='utf8').splitlines():
        digest,name=line.split('  ',1)
        path=old/name.split('/')[-1] if name in ('README.md','.github/workflows/validation.yml') else ROOT/name
        require(hashlib.sha256(path.read_bytes()).hexdigest()==digest,name)
    previous([])
    require(canonical(study())==canonical(json.loads((ROOT/'summary23.json').read_bytes())),'mode drift')
    print('Operational state study matched',flush=True)
    if paths:
        rows=live(paths)
        print('Live outputs matched across',len(rows),'pairs',flush=True)
    print('Study 23 verified',sys.version.split()[0])


if __name__=='__main__':verify(sys.argv[1:])
