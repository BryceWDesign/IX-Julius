"""Offline correctness gates, independent of machine speed."""
import hashlib
import json
from pathlib import Path
import sys
from study27 import ROOT
from study29 import study
from sparse29 import sparse
from verify28 import verify as previous
from julius.core import require


def verify(paths):
    old = ROOT/'history/study28'
    for manifest in (old/'SHA256SUMS', ROOT/'freeze29.sha256'):
        for line in manifest.read_text(encoding='utf8').splitlines():
            digest, name = line.split('  ', 1)
            path = old/Path(name).name if name in ('README.md', '.github/workflows/validation.yml') else ROOT/name
            require(hashlib.sha256(path.read_bytes()).hexdigest() == digest, name)
    require(study(paths) == json.loads((ROOT/'summary29.json').read_bytes()), 'integration mismatch')
    require(dict(sparse(paths)) == json.loads((ROOT/'coverage29.json').read_bytes()), 'coverage mismatch')
    print('Integrated workflow matched', 'live' if paths else 'offline', flush=True)
    previous(paths)
    print('Study 29 verified', sys.version.split()[0])


if __name__ == '__main__':
    verify(sys.argv[1:])
