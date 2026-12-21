"""Confirm the two target-aware controls using real detached Zero monitor states."""
import sys,subprocess,tempfile,threading,json,gzip
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from worlds6 import generate,WORLDS,LAYOUTS
from fresh6 import FRESH
from julius.live import parents,ROOT
from julius.core import require,canonical

def confirm(seed,layout,roots):
    d,prior,truth=generate(seed,layout)
    def neighbors(x):
        return sum(sum(i!=j for i,j in zip(x,t))==1 for t in d['target'])
    def kernel(x):
        return sum(1<<sum(i==j for i,j in zip(x,t)) for t in d['target'])
    picks={k:max(d['pool'],key=fn) for k,fn in [('neighbors',neighbors),('kernel',kernel)]}
    with tempfile.TemporaryDirectory() as cwd,subprocess.Popen(
            [sys.executable,'-I','-S','-B',ROOT/'monitor6.py',roots['zero']],cwd=cwd,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
        def ask(msg):
            p.stdin.write(canonical(msg)+b'\n')
            p.stdin.flush()
            return json.loads(p.stdout.readline())
        timer=threading.Timer(60,p.kill)
        timer.start()
        try:
            pre=ask(dict(d,**prior))
            results=[]
            for w in WORLDS:
                for method,x in picks.items():
                    y=truth(x,w)
                    results.append(dict(world=w,arm=method,x=x,y=y,**ask([x,y])))
            p.stdin.close()
            require(p.wait(timeout=10)==0,'worker')
        finally:
            timer.cancel()
            if p.poll() is None:p.kill()
    return dict(seed=seed,layout=layout,zero=pre,results=results)

if __name__=='__main__':
    jobs=[(s,l) for s in FRESH for l in LAYOUTS]
    with parents(sys.argv[2:]) as paths,ThreadPoolExecutor(4) as pool:
        rows=list(pool.map(lambda j:confirm(*j,paths),jobs))
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(rows),mtime=0))
