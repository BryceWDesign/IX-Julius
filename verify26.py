"""Recompute Study 26 and run durable transfer in separate processes."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from study23 import ROOT, read
from verify25 import verify as previous
from julius.core import canonical, require
from study26 import study, SEEDS, ARMS, world


def demo():
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp)/'local.db'
        def call(n, *args):
            return json.loads(subprocess.check_output([sys.executable, '-B', ROOT/f'run{n}.py', db, *args]))
        call(23, 'init')
        call(23, 'mode', 'exploratory')
        first = ROOT/'example25.json'
        v = call(25, 'start', 'old', first)
        for value in (1, 0):
            v = call(25, 'answer', 'old', v['anchor'], v['source'], str(value))
        call(23, 'mode', 'consolidation')
        r = call(26, 'archive', 'history', 'old')
        require(r['observations'] == 14, 'history')
        call(23, 'mode', 'exploratory')
        spec = dict(memory='history', anchor=r['anchor'], known=[], source='demo-v1',
                    targets=json.loads(first.read_bytes())['targets'])
        p = Path(tmp)/'new.json'
        p.write_bytes(canonical(spec))
        w = call(26, 'start', 'new', p)
        require(w['imported'] == 14 and w['decision']['answers'] == v['decision']['answers'], 'reuse')
        _, targets, observe = world(251003, 'majority')
        for _ in range(2):
            require(call(26, 'show', 'new') == w, 'restart')
            if w['decision']['question'] is None:
                break
            x = tuple(w['decision']['question'])
            require(x not in targets, 'protected')
            w = call(26, 'answer', 'new', w['anchor'], w['source'], str(observe(x)))
        require(call(23, 'status')['mode'] == 'resting', 'mode')
        print('Durable transfer matched', w['used'], w['decision']['answers'].count(None), flush=True)


def verify(paths):
    old = ROOT/'history/study25'
    for manifest in (old/'SHA256SUMS', ROOT/'freeze26.sha256'):
        for line in manifest.read_text(encoding='utf8').splitlines():
            digest, name = line.split('  ', 1)
            path = old/Path(name).name if name in ('README.md', '.github/workflows/validation.yml') else ROOT/name
            require(hashlib.sha256(path.read_bytes()).hexdigest() == digest, name)
    result, records = study()
    require(canonical(result) == canonical(json.loads((ROOT/'summary26.json').read_bytes())), 'totals')
    for f in ('traces26.gz', 'reverse26.gz'):
        require(canonical(records) == canonical(read(ROOT/f)), 'trace')
    for s in SEEDS:
        a, b = [records[f'{s}/{family}'] for family in ('xor', 'hidden')]
        require(a['prior'] == b['prior'], 'prior leak')
        for arm in ARMS:
            require(all(a[arm][k] == b[arm][k] for k in ('steps', 'answers')), 'target leak')
    demo()
    previous(paths)
    print('Study 26 verified', sys.version.split()[0])


if __name__ == '__main__':
    verify(sys.argv[1:])
