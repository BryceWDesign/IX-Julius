"""Reproducible cross-process checks. All databases live in temporary directories."""
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import os,json,sys,subprocess
from julius.runtime import Runtime,create
from julius.core import require,ContractError
from fresh20 import batch
from compare import read

ROOT=Path(__file__).resolve().parent
CTX=dict(scope='study',revision='v1',origin='host')
POINTS=('reserve-before','reserve-after','publish-before','publish-after','withdraw-before','withdraw-after')


def check(view,d):
    require(view['phase']=='complete' and view['outputs']=={
        m:[x[m] for x in d['decisions']] for m in ('julius','combined')},'output drift')


def crash(path,point):
    name,r,_=next(batch())
    result=read(ROOT/'fresh20.gz')[name]
    store=Runtime(path)
    def terminate(stage):
        if point==stage:os._exit(70)
    store._point=terminate
    view=store.submit('job',r,lambda _:result,**CTX)
    store.withdraw('job',view['anchor'],'superseded')
    raise AssertionError('missing process exit')


def crashes(tmp,results):
    counts={}
    name,r,_=next(batch())
    d=results[name]
    for point in POINTS:
        path=tmp/(point+'.sqlite3')
        create(path)
        proc=subprocess.run([sys.executable,'-B',Path(__file__).resolve(),'stop',path,point],timeout=60)
        require(proc.returncode==70,'wrong exit')
        store=Runtime(path)
        try:view=store.show('job')
        except ContractError as exc:
            require(point=='reserve-before' and str(exc)=='unknown job','unexpected missing state')
            view=dict(phase='absent',attempt=0,outputs=None)
        expected={'reserve-before':'absent','reserve-after':'pending','publish-before':'pending',
                  'publish-after':'complete','withdraw-before':'complete','withdraw-after':'withdrawn'}[point]
        require(view['phase']==expected and view['attempt']==int(expected!='absent'),'state drift')
        if expected!='complete':require(view['outputs'] is None,'leak')
        calls=[]
        def infer(req):
            calls.append(1)
            return d
        if expected=='pending':
            require(store.submit('job',r,infer,**CTX)==view,'duplicate')
            recovered=store.retry('job',view['anchor'],infer)
            require(recovered['attempt']==2,'lost reservation')
        else:recovered=store.submit('job',r,infer,**CTX)
        if expected=='withdrawn':require(recovered==view,'resurrection')
        else:check(recovered,d)
        require(len(calls)==int(expected in ('absent','pending')),'dispatch')
        counts[point]=[expected,recovered['phase'],recovered['attempt']]
    return counts


def study():
    results=read(ROOT/'fresh20.gz')
    with TemporaryDirectory() as dirname:
        tmp=Path(dirname)
        path=tmp/'all.sqlite3'
        create(path)
        c=Counter()
        def forbidden(_):raise AssertionError('repeated inference')
        for n,r,_ in batch():
            d=results[n]
            v=Runtime(path).submit(n,r,lambda _:d,**CTX)
            check(v,d)
            require(Runtime(path).show(n,v['anchor'])==v,'reopen')
            require(Runtime(path).submit(n,r,forbidden,**CTX)==v,'repeat')
            c[r['domain']]+=1
            c['targets']+=len(r['targets'])
            c['duplicates']+=1
            retired=Runtime(path).withdraw(n,v['anchor'],'evidence changed')
            require(Runtime(path).show(n)==retired and retired['outputs'] is None,'retirement')
            c['withdrawals']+=1
        return dict(batches=c,exits=crashes(tmp,results))


def live(paths):
    results=read(ROOT/'fresh20.gz')
    with TemporaryDirectory() as dirname:
        path=Path(dirname)/'live.sqlite3'
        def cli(*args):
            return json.loads(subprocess.check_output([sys.executable,'-B',ROOT/'run22.py',path,*args]))
        cli('init')
        for name in ('bits','numbers','grids'):
            source=ROOT/('example-'+name+'.json')
            key=next(n for n,r,_ in batch() if r==json.loads(source.read_bytes()))
            args=['submit',name,source,*paths,'--scope','demo','--revision','v1','--origin','host']
            v=cli(*args)
            check(v,results[key])
            require(cli('show',name,'--anchor',v['anchor'])==v,'restart')
            require(cli(*args)==v,'duplicate')
            print('Native match',name,flush=True)
        proc=subprocess.run([sys.executable,'-B',Path(__file__).resolve(),'interrupt',path,*paths],
                            timeout=180)
        require(proc.returncode==71,'live interruption')
        pending=cli('show','interrupted')
        require(pending['phase']=='pending' and pending['outputs'] is None,'partial result')
        v=cli('retry','interrupted',pending['anchor'],*paths)
        require(v['attempt']==2 and v['generation']==3,'retry charge')
        check(v,results['bits/nested/202000'])
        require(cli('show','interrupted')==v,'recovered result')
        print('Interrupted live batch recovered',flush=True)


def interrupt(path,*paths):
    from julius.live import parents
    from run20 import process
    r=json.loads((ROOT/'example-bits.json').read_bytes())
    def infer(request):
        with parents(paths) as roots:
            d=process(request,roots)
        require(d==read(ROOT/'fresh20.gz')['bits/nested/202000'],'live drift')
        os._exit(71)
    Runtime(path).submit('interrupted',r,infer,**CTX)


if __name__=='__main__':
    if sys.argv[1:2]==['stop']:crash(*sys.argv[2:])
    elif sys.argv[1:2]==['interrupt']:interrupt(*sys.argv[2:])
    else:print(json.dumps(study(),sort_keys=True,indent=2))
