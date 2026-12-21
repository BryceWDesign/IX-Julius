"""Audit every representation score with direct counts, then optionally refit both engines."""
from itertools import combinations
from pathlib import Path
import hashlib,subprocess,sys,tempfile,json
from julius.core import require,canonical
from julius.reconstruct import DOMAIN,INDEX,catalog,transform,training_scores
from worlds13 import suite,SEEDS
from transfer13 import FRESH,tasks,score as holdout
from score13 import score,load,ROOT


def audit():
    # Construct distinct partitions by indexing each example into one of four cells.
    unique={}
    groups=[]
    for code in catalog():
        points=[transform(x,code) for x in DOMAIN]
        require(len(set(points))==64,'collision')
        indices=[]
        for a,b in combinations(range(6),2):
            keys=bytes(2*x[a]+x[b] for x in points)
            indices.append(unique.setdefault(keys,len(unique)))
        groups.append(indices)
    for s in (*SEEDS,*FRESH):
        if s in SEEDS:
            source,offers,_,_=suite(s)
        else:
            source,jobs=tasks(s)
            offers=[t for _,_,t in jobs]
        for task in source+offers:
            examples=[(INDEX[x],y) for x,y in task['train']]
            costs=[]
            for keys in unique:
                counts=[0]*8
                for index,y in examples:counts[keys[index]+4*y]+=1
                costs.append(sum(min(counts[i],counts[i+4]) for i in range(4)))
            check=tuple(min(costs[j] for j in group) for group in groups)
            require(training_scores(tuple(task['train']))==check,'independent partition score')


def verify(paths):
    for file in ('SHA256SUMS','freeze13.sha256','followup13.sha256','history/study12/SHA256SUMS'):
        for line in (ROOT/file).read_text().splitlines():
            digest,name=line.split('  ',1)
            if file.startswith('history/') and name=='README.md':name='history/study12/README.md'
            require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name)
    audit()
    rows=load('live13.gz')
    fresh=load('fresh13.gz')
    require(canonical(rows)==canonical(load('reverse13.gz')),'order drift')
    require(canonical(fresh)==canonical(load('revfresh13.gz')),'followup drift')
    require(canonical(score(rows))==canonical(json.loads((ROOT/'summary13.json').read_bytes())),'primary')
    require(canonical(holdout(fresh))==canonical(json.loads((ROOT/'fresh13.json').read_bytes())),'followup')
    print('Representations, ablations, independent counts and transfer verified.',flush=True)
    subprocess.run([sys.executable,'-B','-m','unittest','-v'],cwd=ROOT,check=True)
    if paths:
        with tempfile.TemporaryDirectory() as tmp:
            for script,reference in [('study13.py',rows),('transfer13.py',fresh)]:
                path=Path(tmp)/(script+'.gz')
                subprocess.run([sys.executable,'-B',ROOT/script,path,*paths],check=True,stdout=subprocess.DEVNULL)
                require(canonical(load(path))==canonical(reference),'live replay drift')
                print('Fresh native match',script,flush=True)
    print('Verified',sys.version.split()[0])

if __name__=='__main__':
    require(len(sys.argv) in (1,3),'supply both archives or neither')
    verify(sys.argv[1:])
