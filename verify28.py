"""Offline correctness gates, independent of machine speed."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from study27 import ROOT
from study28 import check, setup, Memory
from verify27 import verify as previous
from julius.core import require


def verify(paths):
    old = ROOT/'history/study27'
    for manifest in (old/'SHA256SUMS', ROOT/'freeze28.sha256'):
        for line in manifest.read_text(encoding='utf8').splitlines():
            digest, name = line.split('  ', 1)
            path = old/Path(name).name if name in ('README.md', '.github/workflows/validation.yml') else ROOT/name
            require(hashlib.sha256(path.read_bytes()).hexdigest() == digest, name)
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp)/'batch.db'
        setup(db)
        require(check(db) == json.loads((ROOT/'summary28.json').read_bytes()), 'admission drift')
        keys = ['q0', 'q1', 'q0', 'q0']
        result = json.loads(subprocess.check_output(
            [sys.executable, '-B', ROOT/'run28.py', db, '--capacity', '4', '--bytes', '512', 'batch', *keys]))
        require(result['views'] == [Memory(db).inspect(k) for k in keys], 'batch results')
        stats = result['cache']
        require(stats['hits'] == 1 and stats['misses'] == 3 and stats['capacity'] == 4
                and stats['byte_limit'] == 512, 'cache')
    print('Adaptive replay and memory controls matched', flush=True)
    previous(paths)
    print('Study 28 verified', sys.version.split()[0])


if __name__ == '__main__':
    verify(sys.argv[1:])
