"""Single-use live coordinator. Inputs and audit requests belong to the trusted host."""
from pathlib import Path
from contextlib import contextmanager
from zipfile import ZipFile
import hashlib,json,sys,subprocess,tempfile,time
from .core import Episode,Limits,require,canonical,fingerprint
from .policy import choose
from . import worker,spatial

ROOT=Path(__file__).resolve().parent
SOURCES={
    'zero':('IX-Zero-main','eb6eb0d7c3973ffd0a3f3e33d05e5d14cb8f4070',
            '0a8883e49c0ffdbb1bd0544b6c6f3ecbf39b1484af84a762aebf297aa7452e89'),
    'vincent':('IX-Vincent-main','3d3a076c85603db7313e8213820faab29f5b7cc3',
               'd3f2a3cf8929c216b43da5226917f9d0af8154fa4a0611f0ad2ec5f3fdf2cdf0')}
LIMITS={'bits':Limits(3,46,2,24),'numbers':Limits(2,16,2,24),'grids':Limits(2,8,2,8)}
METHODS=('random','distance','projection')

@contextmanager
def parents(paths):
    """Only extract the two pinned parent snapshots, from the same verified bytes."""
    with tempfile.TemporaryDirectory() as tmp:
        import io
        parents={}
        for path in paths:
            raw=Path(path).read_bytes()
            sha=hashlib.sha256(raw).hexdigest()
            name=next((k for k,v in SOURCES.items() if v[2]==sha),None)
            require(name is not None and name not in parents,'unrecognized or duplicate ZIP')
            folder,version,_=SOURCES[name]
            with ZipFile(io.BytesIO(raw)) as z:
                require(z.comment.decode()==version,'revision')
                z.extractall(tmp)
            parents[name]=Path(tmp)/folder
            del raw
        require(set(parents)==set(SOURCES),'both parent archives required')
        yield parents

def encode(request):
    grid=request['domain']=='grids'
    training=[{'input':x,'output':y} if grid else {'x':x,'y':y} for x,y in request['training']]
    payload=dict(domain=request['domain'],training=training,inputs=request['inputs'])
    normalized=json.loads(canonical(payload))
    (spatial.check if grid else worker.validate)(normalized)
    return normalized

def invoke(arm,parent,payload):
    script=ROOT/('spatial.py' if payload['domain']=='grids' else 'worker.py')
    with tempfile.TemporaryDirectory() as cwd:
        proc=subprocess.run([sys.executable,'-I','-S','-B',script,arm,Path(parent).resolve()],
                            cwd=cwd,input=canonical(payload),capture_output=True,timeout=60)
        if proc.returncode:
            raise RuntimeError(proc.stderr.decode(errors='replace')[-1200:])
        return json.loads(proc.stdout)

class Batch:
    """One dispatch per arm, separate validation views, no callbacks until all views freeze."""
    def __init__(self,*,context,domain,root,training,inputs,audit,pool,targets,
                 methods=METHODS,limits=None):
        require(domain in LIMITS,'domain')
        require(methods and len(set(methods))==len(methods) and set(methods)<=set(METHODS),'methods')
        self.methods=tuple(methods)
        self.limits=limits or LIMITS[domain]
        self.arms={k:s[1] for k,s in SOURCES.items()}
        if domain=='bits':self.arms['tree']=self.arms['zero']
        self.audit=tuple(audit)
        self.episodes={k:Episode(context,domain,root,training,inputs,audit,pool,targets,
                                  self.arms,self.limits) for k in methods}
        first=self.episodes[self.methods[0]]
        request=first.request()
        self._packet=canonical(encode(request))
        require(len(pool)>=2 and self.limits.probes>=2 and
                len(training)+len(audit)+2<=self.limits.labels,'probe grant')
        self.choices={m:choose(domain,[x for x,y in request['training']],request['inputs'],
                               list(audit),list(pool),m) for m in methods}
        self.log=[]
        self.used=False

    def run(self,paths,reveal,*,reverse=False):
        require(not self.used,'spent batch')
        self.used=True
        raw={}
        try:
            require(set(paths)==set(SOURCES),'missing parent')
            for arm in sorted(self.arms,reverse=reverse):
                require(len(self.log)<self.limits.calls,'call budget')
                packet=json.loads(self._packet)
                expected=fingerprint([arm,packet])
                tickets={m:e.ticket(arm) for m,e in self.episodes.items()}
                item=dict(arm=arm,binding=expected,status='failed')
                self.log.append(item)
                start=time.monotonic_ns()
                try:
                    result=invoke(arm,paths['zero' if arm=='tree' else arm],packet)
                    require(type(result) is dict and set(result) in
                            ({'values','work','cpu','binding'},{'values','work','cpu','binding','rss'})
                            and result['binding']==expected,'response binding')
                    for m,e in self.episodes.items():
                        e.submit(arm,tickets[m],result['values'],result['work'],result['cpu'])
                    raw[arm]=result['values']
                    item.update(status='accepted',cpu=result['cpu'],work=result['work'])
                finally:
                    item['wall_ns']=time.monotonic_ns()-start
            commitments={m:e.freeze(self.choices[m]) for m,e in self.episodes.items()}
            views={}
            for m,e in self.episodes.items():
                allowed=self.audit+tuple(self.choices[m])
                views[m]=e.seal(commitments[m],reveal(m,allowed))
            return dict(offers=raw,choices=self.choices,attempts=self.log,views=views)
        except Exception as exc:
            for e in self.episodes.values():
                e.retire(type(exc).__name__)
            raise
