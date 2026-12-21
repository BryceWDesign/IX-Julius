"""Milestone inventory, coordinator replay, paired scores and optional live replication."""
import argparse,hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from unittest.mock import patch
from julius.core import require,canonical,fingerprint
from campaign import evaluate
from compare import read
from verify import inspect
from study20 import cases
from score20 import score
from fresh20 import score as follow,batch
from audit20 import audit

ROOT=Path(__file__).resolve().parent


def replay(rows):
    jobs=list(cases())
    normalized={}
    for row in rows:
        i=row['case']
        rev=row['reverse']
        attempts=iter(row['attempts'])
        def recorded(arm,parent,packet):
            a=next(attempts)
            require(a['arm']==arm and a['binding']==fingerprint([arm,packet])
                    and a['status']=='accepted','request')
            return dict(binding=a['binding'],work=a['work'],cpu=a['cpu'],values=row['offers'][arm])
        with patch('julius.live.invoke',recorded):
            again=evaluate(i,jobs[i],{'zero':'.','vincent':'.'},rev)
        for key in ('views','choices','offers'):
            require(canonical(again[key])==canonical(row[key]),'replay '+key)
        normalized[i]=dict(offers={k:v[::-1] if rev else v for k,v in row['offers'].items()},
                           work={a['arm']:a['work'] for a in row['attempts']},
                           choices={k:[len(jobs[i]['inputs'])-1-j if rev else j for j in v]
                                    for k,v in row['choices'].items()})
    return fingerprint(normalized)


def inventory():
    for f in ('SHA256SUMS','freeze20.sha256','followup20.sha256','history/study19/SHA256SUMS'):
        for line in (ROOT/f).read_text(encoding='utf8').splitlines():
            digest,name=line.split('  ',1)
            if f.startswith('history/') and name=='README.md':name='history/study19/README.md'
            require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name)


def verify(paths):
    inventory()
    inspect(read(ROOT/'regression20.gz'))
    print('Original campaign verified',flush=True)
    main,reverse,extra,other=[read(ROOT/(name+'20.gz')) for name in ('live','reverse','fresh','revfresh')]
    signature=replay(main)
    require(signature==replay(reverse),'primary repeat')
    require(canonical(extra)==canonical(other),'interface repeat')
    for name,r in [('summary',score(main)),('summary',score(reverse)),('fresh',follow(extra)),('audit',audit(main,extra))]:
        require(canonical(r)==canonical(json.loads((ROOT/(name+'20.json')).read_bytes())),name)
    print('New cases and controls verified',flush=True)
    subprocess.run([sys.executable,'-B','-m','unittest','-v'],cwd=ROOT,check=True)
    if paths:
        require(len(paths)==2,'two pinned archives')
        with tempfile.TemporaryDirectory() as tmp:
            for script in ('campaign','study20','fresh20'):
                out=Path(tmp)/(script+'.gz')
                args=[*paths,'--out',out] if script=='campaign' else [out,*paths]
                subprocess.run([sys.executable,'-B',ROOT/(script+'.py'),*args],
                               check=True,stdout=subprocess.DEVNULL)
                data=read(out)
                if script=='campaign':inspect(data)
                elif script=='study20':
                    require(replay(data)==signature and score(data)==score(main),'live primary')
                else:require(canonical(data)==canonical(extra),'live interface')
                print('Fresh native match',script,flush=True)
    print('Verified',sys.version.split()[0])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('parents',nargs='*')
    parser.add_argument('--history',action='store_true')
    args=parser.parse_args()
    verify(args.parents)
    if args.history:subprocess.run([sys.executable,'-B',ROOT/'history20.py'],check=True)
