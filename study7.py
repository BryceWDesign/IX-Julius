"""Freeze the selector and controls before the evaluator queries any prospective labels."""
import sys,subprocess,tempfile,threading,time,json,gzip
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from julius.core import canonical,require,fingerprint
from julius.live import parents,ROOT
from julius.router import ARMS,PRICES,dispatch,probe
from worlds7 import generate,WORLDS,SEEDS,LAYOUTS

def plan(model,d,forecast,reverse=False):
    # Adaptive dispatch never receives the other methods' choices.
    out={}
    arms=list(PRICES)+list(ARMS)
    for k in (arms[::-1] if reverse else arms):
        start=time.thread_time_ns()
        if k in PRICES:
            rec=dispatch(model,d,forecast,k)
        else:
            rec=dict(arm=k,x=probe(k,d,forecast))
        rec['cpu_ns']=time.thread_time_ns()-start
        out[k]=rec
    return out

def trial(paths,model,s,l,reverse):
    d,prior,truth=generate(s,l)
    with tempfile.TemporaryDirectory() as tmp,subprocess.Popen(
        [sys.executable,'-I','-B','-S',ROOT/'monitor7.py',paths['zero']],cwd=tmp,
        stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
        timer=threading.Timer(60,p.kill)
        timer.start()
        def ask(x):
            p.stdin.write(canonical(x)+b'\n')
            p.stdin.flush()
            return json.loads(p.stdout.readline())
        try:
            z=ask(dict(d,**prior))
            plans=plan(model,d,z['pre']['values'],reverse)
            seal=fingerprint([d,z,plans])
            observations={}
            routes={}
            for w in (WORLDS[::-1] if reverse else WORLDS):
                routes[w]={}
                for k,a in plans.items():
                    x=a['x']
                    if x is None:routes[w][k]=None;continue
                    require(x in d['pool'],'ineligible')
                    y=truth(x,w)
                    key=f"{d['pool'].index(x)}-{y}"
                    if key not in observations:
                        observations[key]=dict(x=x,y=y,**ask([x,y]))
                    routes[w][k]=key
            p.stdin.close()
            require(p.wait(timeout=10)==0,'monitor')
        finally:
            timer.cancel()
            if p.poll() is None:p.kill()
    return dict(seed=s,layout=l,zero=z,plans=plans,seal=seal,observations=observations,routes=routes)

def run(paths,reverse):
    sys.path.insert(0,str(paths['vincent']))
    try:
        from vincent.factorization import investigate_factorization
        from julius.challenge import alternatives
        alternatives()
        model=json.loads((ROOT.parent/'model7.json').read_bytes())
        jobs=[(s,l) for s in SEEDS for l in LAYOUTS]
        if reverse:jobs.reverse()
        with ThreadPoolExecutor(4) as ex:
            rows=list(ex.map(lambda pair:trial(paths,model,*pair,reverse),jobs))
        return rows[::-1] if reverse else rows
    finally:sys.path.pop(0)

if __name__=='__main__':
    with parents(sys.argv[2:4]) as paths:
        rows=run(paths,'--reverse' in sys.argv[4:])
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(rows),mtime=0))
