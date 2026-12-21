"""Offline correctness gates, independent of machine speed."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from study27 import ROOT, compare, setup, Memory
from verify26 import verify as previous
from julius.core import require


def verify(paths):
    old = ROOT/'history/study26'
    for manifest in (old/'SHA256SUMS', ROOT/'freeze27.sha256'):
        for line in manifest.read_text(encoding='utf8').splitlines():
            digest, name = line.split('  ', 1)
            path = old/Path(name).name if name in ('README.md', '.github/workflows/validation.yml') else ROOT/name
            require(hashlib.sha256(path.read_bytes()).hexdigest() == digest, name)
    require(compare() == json.loads((ROOT/'summary27.json').read_bytes()), 'planning drift')
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp)/'batch.db'
        setup(db)
        keys = ['new', 'second', 'new']
        result = json.loads(subprocess.check_output([sys.executable, '-B', ROOT/'run27.py', db, 'batch', *keys]))
        require(result['views'] == [Memory(db).inspect(k) for k in keys], 'batch results')
        require(result['cache'] == dict(hits=2, misses=1, currsize=1, maxsize=32), 'cache')
    print('Batch and planning checks passed', flush=True)
    previous(paths)
    print('Study 27 verified', sys.version.split()[0])


if __name__ == '__main__':
    verify(sys.argv[1:])
