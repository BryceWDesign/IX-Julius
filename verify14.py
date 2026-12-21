"""Check all three experiments, with optional native refits."""
import hashlib,json,sys,subprocess,tempfile
from pathlib import Path
from julius.core import canonical,require
from julius.reconstruct import DOMAIN,INDEX,catalog,transform
from score14 import ROOT,load,score
from worlds14 import suite,SEEDS
from fresh14 import score as order_score
from group14 import score as group_score


def audit():
    # Count all single-edit fits via explicit cell mappings, independently of width.
    from itertools import combinations
    unique=set()
    for code in catalog():
        points=[transform(x,code) for x in DOMAIN]
        for a,b in combinations(range(6),2):
            unique.add(bytes(2*x[a]+x[b] for x in points))
    def fits(y):
        for cells in unique:
            table={}
            for key,v in zip(cells,y,strict=True):
                if key in table and table[key]!=v:break
                table[key]=v
            else:return True
        return False
    for s in SEEDS:
        _,_,laws=suite(s)
        yield [fits(y) for y in list(laws)[2:]]


def verify(paths):
    for file in ('SHA256SUMS','freeze14.sha256','followup14.sha256','group14.sha256','history/study13/SHA256SUMS'):
        for line in (ROOT/file).read_text().splitlines():
            digest,name=line.split('  ',1)
            if file.startswith('history/') and name=='README.md':name='history/study13/README.md'
            require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name)
    jobs=[('live14','reverse14','summary14','study14',score),
          ('fresh14','revfresh14','fresh14','fresh14',order_score),
          ('group14','revgroup14','group14','group14',group_score)]
    for data,reverse,summary,script,fn in jobs:
        records=load(data+'.gz')
        require(canonical(records)==canonical(load(reverse+'.gz')),'repeat '+data)
        result=fn(records)
        require(canonical(result)==canonical(json.loads((ROOT/(summary+'.json')).read_bytes())),'score '+data)
        if data=='live14':
            for ok,r in zip(audit(),result['records'],strict=True):
                require(ok==[v[0]<=2 for v in r['widths'].values()],'single-edit feasibility')
        print('Verified',data,flush=True)
    subprocess.run([sys.executable,'-B','-m','unittest','-v'],cwd=ROOT,check=True)
    if paths:
        with tempfile.TemporaryDirectory() as tmp:
            for data,reverse,summary,script,fn in jobs:
                path=Path(tmp)/(script+'.gz')
                subprocess.run([sys.executable,'-B',ROOT/(script+'.py'),path,*paths],check=True,stdout=subprocess.DEVNULL)
                require(canonical(load(path))==canonical(load(data+'.gz')),'native drift')
                print('Fresh native match',script,flush=True)
    print('Verified',sys.version.split()[0])

if __name__=='__main__':
    require(len(sys.argv) in (1,3),'supply both parent ZIPs or neither')
    verify(sys.argv[1:])
