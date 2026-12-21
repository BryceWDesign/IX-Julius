"""Recreate each cumulative milestone in isolation from its own manifest."""
from pathlib import Path
import hashlib,tempfile,subprocess,sys
from julius.core import require

ROOT=Path(__file__).resolve().parent


def replay(n):
    home=ROOT/'history' if n==5 else ROOT/'history'/('study'+str(n))
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        manifest=(home/'SHA256SUMS').read_bytes()
        (folder/'SHA256SUMS').write_bytes(manifest)
        for line in manifest.decode().splitlines():
            digest,name=line.split('  ',1)
            source=(home if name=='README.md' else ROOT)/name
            dest=folder/name
            require(dest.resolve().is_relative_to(folder.resolve()),'path')
            raw=source.read_bytes()
            require(hashlib.sha256(raw).hexdigest()==digest,name)
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(raw)
        script='verify.py' if n==5 else f'verify{n}.py'
        p=subprocess.run([sys.executable,'-B',script],cwd=folder,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        if p.returncode:raise RuntimeError(p.stdout.decode(errors='replace')[-1200:])
        print('Verified study',n,len(manifest.splitlines()),'files',flush=True)


if __name__=='__main__':
    for n in range(5,20):replay(n)
