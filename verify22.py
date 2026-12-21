"""Verify archived decisions, persistent runtime and crash recovery."""
import sys,json,hashlib,subprocess
from study22 import ROOT,study,live
from verify21 import verify as previous
from julius.core import require,canonical


def verify(paths):
    require(len(paths) in (0,2),'provide both pinned parent archives or neither')
    old=ROOT/'history/study21'
    moved={'README.md':'README.md','.github/workflows/validation.yml':'validation.yml',
           '.gitignore':'gitignore','verify21.py':'verify21.py'}
    for line in (old/'SHA256SUMS').read_text(encoding='utf8').splitlines():
        digest,name=line.split('  ',1)
        path=old/moved[name] if name in moved else ROOT/name
        require(hashlib.sha256(path.read_bytes()).hexdigest()==digest,name)
    previous([])
    require(canonical(study())==canonical(json.loads((ROOT/'summary22.json').read_bytes())),'recovery drift')
    print('72 batches and six forced process exits matched',flush=True)
    if paths:live(paths)
    print('Study 22 verified',sys.version.split()[0])


if __name__=='__main__':verify(sys.argv[1:])
