"""Rebuild the previous milestone, verify state compatibility and optionally rerun parents."""
import sys,subprocess,tempfile,hashlib,json
from pathlib import Path
from julius.core import canonical,require
from study21 import ROOT,read,study,generate
from live21 import audit
from verify20 import verify as milestone


def verify(paths):
    require(len(paths) in (0,2),'provide both archives or neither')
    for name in ('freeze21.sha256','live21.sha256','history/study20/SHA256SUMS'):
        for line in (ROOT/name).read_text(encoding='utf8').splitlines():
            digest,f=line.split('  ',1)
            path=ROOT/f
            if name.startswith('history/') and f=='.gitignore':path=ROOT/'history/study21/gitignore'
            if name.startswith('history/') and f in ('README.md','.github/workflows/validation.yml'):
                path=ROOT/'history/study20'/Path(f).name
            require(hashlib.sha256(path.read_bytes()).hexdigest()==digest,f)
    milestone([])
    data=read(ROOT/'snapshots21.gz')
    receipts=json.loads((ROOT/'receipts21.json').read_bytes())
    results=read(ROOT/'fresh20.gz')
    require(canonical(generate(results))==canonical([data,receipts]),'packet rebuild')
    report=study(data,receipts,results)
    require(canonical(report)==canonical(json.loads((ROOT/'summary21.json').read_bytes())),'study drift')
    native=read(ROOT/'live21.gz')
    require(canonical(native)==canonical(read(ROOT/'reverse21.gz')),'native ordering')
    result=audit(native)
    require(result==dict(restores=36,twins=6,answered_changed_points=6),'twin evidence')
    print('Compatibility checks passed',result,flush=True)
    if paths:
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'replica.gz'
            subprocess.run([sys.executable,'-B',ROOT/'live21.py',out,*paths],check=True)
            require(canonical(read(out))==canonical(native),'live replication')
            print('Fresh native bridge match',flush=True)
    print('Study 21 verified',sys.version.split()[0])


if __name__=='__main__':verify(sys.argv[1:])
