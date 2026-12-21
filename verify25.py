"""Verify inherited checks, frozen study, paired worlds and durable demo."""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from study23 import ROOT, read
from verify24 import verify as previous
from julius.core import canonical, require
from study25 import study, SEEDS, ARMS, world


def cli():
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp)/'demo.db'
        def call(n, *args):
            return json.loads(subprocess.check_output([sys.executable, '-B', ROOT/f'run{n}.py', db, *args]))
        call(23, 'init')
        call(23, 'mode', 'exploratory')
        v = call(25, 'start', 'demo', ROOT/'example25.json')
        _, targets, observe = world(251003, 'majority')
        for reply in (1, 0):
            require(v == call(25, 'show', 'demo'), 'restart')
            x = tuple(v['decision']['question'])
            require(x not in targets and observe(x) == reply, 'fixture')
            follow = v['decision']['simulation']['hypothetical'][reply]['next']
            v = call(25, 'answer', 'demo', v['anchor'], v['source'], str(reply))
            require(v['decision']['question'] == follow, 'branch')
        require(call(23, 'status')['mode'] == 'resting' and v['used'] == 2, 'stop')
        require(v['decision']['answers'].count(None) == 4, 'coverage')
        print('Study 25 process recovery matched', flush=True)


def verify(paths):
    old = ROOT/'history/study24'
    for manifest in (old/'SHA256SUMS', ROOT/'freeze25.sha256'):
        for line in manifest.read_text(encoding='utf8').splitlines():
            digest, name = line.split('  ', 1)
            path = old/Path(name).name if name in ('README.md', '.github/workflows/validation.yml') else ROOT/name
            require(hashlib.sha256(path.read_bytes()).hexdigest() == digest, name)
    result, records = study()
    require(canonical(result) == canonical(json.loads((ROOT/'summary25.json').read_bytes())), 'totals')
    for f in ('traces25.gz', 'reverse25.gz'):
        require(canonical(records) == canonical(read(ROOT/f)), 'trace')
    for s in SEEDS:
        for m in ARMS:
            a, b = [records[f'{s}/{family}/{m}'] for family in ('xor', 'hidden')]
            require(a['steps'] == b['steps'] and a['answers'] == b['answers'], 'target leakage')
    cli()
    previous(paths)
    print('Study 25 verified', sys.version.split()[0])


if __name__ == '__main__':
    verify(sys.argv[1:])
