"""Offline reconstruction by default. Supply both source ZIPs for live re-execution."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
import score7,transfer7,train7
from julius.core import canonical,require

ROOT=score7.ROOT

def inventory():
    for f in ['SHA256SUMS','freeze7.sha256','followup7.sha256']:
        for line in (ROOT/f).read_text().splitlines():
            digest,name=line.split('  ',1)
            require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name)
    for line in (ROOT/'history/transfer/original.sha256').read_text().splitlines():
        digest,name=line.split('  ',1)
        data=(ROOT/('history/transfer' if name=='transfer7.py' else '')/name).read_bytes()
        if name=='FOLLOWUP7.md':data=data.split(b'\nThe first command')[0]
        require(hashlib.sha256(data).hexdigest()==digest,'initial '+name)

def verify(paths):
    inventory()
    require(canonical(train7.fit(score7.MODEL['cpu_ms']))==canonical(score7.MODEL),'prior model')
    summary=json.loads((ROOT/'summary7.json').read_bytes())
    for name,repeat,script in [('live7','reverse7','study7.py'),('gates7','gatesrev7','transfer7.py')]:
        def evaluate(path):
            data=score7.load(path)
            return transfer7.summarize(data) if script=='transfer7.py' else {'xor':score7.report(data)}
        def identities(t):return {k:v['semantic'] for k,v in t.items()}
        for file in (name,repeat):
            t=evaluate(file+'.gz')
            expected=json.loads((ROOT/(file+'.json')).read_bytes()) if script=='transfer7.py' else {'xor':summary[file+'.gz']}
            require(canonical(t)==canonical(expected),'score drift '+file)
            if file==name:ref=identities(t)
            require(ref==identities(t),'order drift')
            print(file,'verified',ref,flush=True)
        if paths:
            with tempfile.TemporaryDirectory() as tmp:
                output=Path(tmp)/'fresh.gz'
                subprocess.run([sys.executable,'-B',ROOT/script,output,*paths],check=True,stdout=subprocess.DEVNULL)
                fresh=evaluate(output)
                require(identities(fresh)==ref,'live replay drift')
                for k,v in fresh.items():print(k,'live match, primary margin',v['primary']['margin'],flush=True)
    subprocess.run([sys.executable,'-B','-m','unittest','-v'],cwd=ROOT,check=True)
    print('Verified',sys.version.split()[0])

if __name__=='__main__':
    require(len(sys.argv) in (1,3),'supply both archives or neither')
    verify(sys.argv[1:])
