"""Release verification. The manifest detects drift relative to the supplied inventory."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys
import zipfile
from julius.core import require
from verify29 import verify as previous

ROOT = Path(__file__).resolve().parent


def inventory(root):
    seen = set()
    paths = set()
    for line in (root/'SHA256SUMS').read_text(encoding='utf8').splitlines():
        digest, name = line.split('  ', 1)
        parts = name.split('/')
        require(all(p and p not in ('.','..') and not p.endswith((' ','.')) and
                    not any(c in p for c in '<>:"\\|?*') and
                    p.split('.')[0].upper() not in {'NUL','CON','PRN','AUX',
                    *('COM'+str(i) for i in range(1,10)), *('LPT'+str(i) for i in range(1,10))}
                    for p in parts), 'invalid path')
        require(name.casefold() not in seen, 'case collision')
        seen.add(name.casefold())
        f = root/name
        require(f.resolve().is_relative_to(root.resolve()) and not f.is_symlink(), 'unsafe member')
        require(sha256(f.read_bytes()).hexdigest() == digest, name)
        paths.add(name)
    actual = {f.relative_to(root).as_posix() for f in root.rglob('*') if f.is_file()
              and not {'.git','__pycache__'}.intersection(f.relative_to(root).parts)}
    require(actual == paths | {'SHA256SUMS'}, 'inventory drift '+str(actual ^ (paths | {'SHA256SUMS'})))
    return len(paths)


def verify(paths):
    require(len(paths) in (0,2), 'supply both parents or neither')
    print('Manifest entries verified', inventory(ROOT), flush=True)
    old = ROOT/'history/study29'
    for line in (old/'SHA256SUMS').read_text(encoding='utf8').splitlines():
        digest, name = line.split('  ',1)
        f = old/Path(name).name if name in ('README.md','.github/workflows/validation.yml') else ROOT/name
        require(sha256(f.read_bytes()).hexdigest() == digest, name)
    with zipfile.ZipFile(ROOT/'arc17.zip') as arc:
        require(arc.testzip() is None and b'Apache License' in arc.read('LICENSE'), 'ARC inventory')
    result = json.loads(subprocess.check_output([sys.executable,'-B','-m','julius','demo'],cwd=ROOT))
    require(result == json.loads((ROOT/'demo30.json').read_bytes()), 'demo drift')
    previous(paths)
    inventory(ROOT)
    print('Study 30 release verified',sys.version.split()[0],flush=True)


if __name__ == '__main__':
    verify(sys.argv[1:])
