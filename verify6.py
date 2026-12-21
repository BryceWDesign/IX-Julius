"""Check Study 06, including fresh sample and live controls."""
import sys,hashlib,json,subprocess,tempfile
from pathlib import Path
from collections import Counter
from julius.core import require,canonical,fingerprint
from score6 import load,report
from stress6 import stats
from worlds6 import generate,WORLDS

ROOT=Path(__file__).resolve().parent

def confirm(rows,controls,summary):
    actual={k:{w:Counter() for w in WORLDS} for k in ['neighbors','kernel']}
    for r,c in zip(rows,controls,strict=True):
        require((r['seed'],r['layout'],r['zero'])==(c['seed'],c['layout'],c['zero']),'fresh state')
        d,_,truth=generate(r['seed'],r['layout'])
        require(len(c['results'])==8 and len({(m['arm'],m['world']) for m in c['results']})==8,'inventory')
        for m in c['results']:
            k,w=m['arm'],m['world']
            def credit(x):
                distances=[sum(a!=b for a,b in zip(x,t)) for t in d['target']]
                return distances.count(1) if k=='neighbors' else sum(2**(6-j) for j in distances)
            x=max(d['pool'],key=credit)
            require(tuple(m['x'])==x and m['y']==truth(x,w) and m['expected']==truth(x,'stable'),'probe')
            require(m['blocked']==(m['expected']!=m['y']),'monitor')
            require(m['post']['values']==([None]*8 if m['blocked'] else r['zero']['pre']['values'][-8:]),'post')
            counts=actual[k][w]
            counts['withdrawals']+=int(m['blocked'])
            counts.update('withheld' if v is None else 'correct' if truth(t,w)==v else 'wrong'
                          for t,v in zip(d['target'],m['post']['values'],strict=True))
    for k,table in actual.items():
        for w,t in table.items():require(t==Counter(summary['scores'][k][w]),'control score')
    return actual

def check():
    for f in ('SHA256SUMS','freeze6.sha256','fresh.sha256'):
        for line in (ROOT/f).read_text().splitlines():
            digest,name=line.split('  ',1)
            require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name)
    for file,second,fn,out in [('results6.json.gz','cross6.json.gz',report,'summary6.json'),
                                ('holdout6.json.gz','holdout313.gz',stats,'fresh-summary.json')]:
        data=load(ROOT/file)
        require(canonical(data)==canonical(load(ROOT/second)),'version drift')
        result=fn(data)
        require(canonical(result)==canonical(json.loads((ROOT/out).read_bytes())),'score drift')
        print(file,len(data),fingerprint(data),flush=True)
    confirm(data,load(ROOT/'confirm6.gz'),result)
    print('Both added controls matched live Zero monitoring.',flush=True)
    subprocess.run([sys.executable,'-B','-m','unittest','-v'],cwd=ROOT,check=True)

def fresh(paths):
    with tempfile.TemporaryDirectory() as tmp:
        for script,file in [('study6.py','results6.json.gz'),('fresh6.py','holdout6.json.gz'),('confirm6.py','confirm6.gz')]:
            output=Path(tmp)/file
            args=[*paths,'--out',output] if script=='study6.py' else [output,*paths]
            subprocess.run([sys.executable,'-B',ROOT/script,*args],check=True)
            require(canonical(load(output))==canonical(load(ROOT/file)),file+' drift')
            print('Fresh replay matched',file,flush=True)

if __name__=='__main__':
    check()
    if len(sys.argv)>1:fresh(sys.argv[1:])
