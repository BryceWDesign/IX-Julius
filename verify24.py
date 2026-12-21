"""Replay both inquiry studies and check cost, leakage, identical worlds and CLI recovery."""
import hashlib,json,sys,subprocess,tempfile
from study23 import ROOT,read
from verify23 import verify as previous
from julius.core import require,canonical
from study24 import study,SEEDS,METHODS,world
from fresh24 import study as follow


def cli():
    with tempfile.TemporaryDirectory() as tmp:
        from pathlib import Path
        db=Path(tmp)/'questions.sqlite3'
        def call(n,*args):
            return json.loads(subprocess.check_output([sys.executable,'-B',ROOT/f'run{n}.py',db,*args]))
        call(23,'init')
        call(23,'mode','exploratory')
        v=call(24,'start','demo',ROOT/'example24.json')
        _,target,label=world(241000,'majority')
        for _ in range(4):
            require(call(24,'show','demo')==v,'reopen')
            x=tuple(v['decision']['question'])
            require(x not in target,'protected')
            v=call(24,'answer','demo',v['anchor'],v['source'],str(label(x)))
        require(v['decision']['reason']=='budget' and call(23,'status')['mode']=='resting','mode')
        require(all(y is None or label(x)==y for x,y in zip(target,v['decision']['answers'],strict=True)),'forecast')
        print('Cross-process inquiry matched',flush=True)


def verify(paths):
    old=ROOT/'history/study23'
    for manifest in (old/'SHA256SUMS',ROOT/'freeze24.sha256',ROOT/'followup24.sha256'):
        for line in manifest.read_text(encoding='utf8').splitlines():
            digest,name=line.split('  ',1)
            path=old/name.split('/')[-1] if name in ('README.md','.github/workflows/validation.yml') else ROOT/name
            require(hashlib.sha256(path.read_bytes()).hexdigest()==digest,name)
    previous(paths)
    result,records=study()
    require(canonical(result)==canonical(json.loads((ROOT/'summary24.json').read_bytes())),'primary')
    require(canonical(follow())==canonical(json.loads((ROOT/'fresh24.json').read_bytes())),'follow-up')
    for f in ('traces24.gz','reverse24.gz'):
        require(canonical(records)==canonical(read(ROOT/f)),'trace')
    for s in SEEDS:
        for m in METHODS:
            a,b=[records[f'{s}/{family}/{m}'] for family in ('xor','hidden')]
            require(a['steps']==b['steps'] and a['final']==b['final'],'target leakage')
    cli()
    print('Study 24 verified',sys.version.split()[0])


if __name__=='__main__':verify(sys.argv[1:])
