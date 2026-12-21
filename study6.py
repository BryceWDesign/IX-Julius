"""One frozen batch of parent proposals. One counterfactual probe per policy and world."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import gzip,json,sys,subprocess,tempfile,threading,argparse
from julius.live import ROOT, parents
from julius.core import canonical,require,fingerprint
from julius.challenge import challenge
from julius.policy import choose
from worlds6 import generate,LAYOUTS,SEEDS,WORLDS

POLICIES=('shuffled','distance','projection','disagreement','vincent','untargeted','julius')

def plan(data,first,vincent):
    require(set(data)=={'train','audit','pool','target'},'unexpected input')
    seen=data['train']+data['audit']
    pool=list(map(tuple,data['pool']))
    targets=list(map(tuple,data['target']))
    observed=[tuple(x) for x,y in seen]
    values=first['pre']['values']
    require(len(values)==64,'forecast inventory')
    forecast=dict(zip(observed+pool+targets,values))
    new=challenge(seen,pool,targets,forecast)
    def simple(method):
        return pool[choose('bits',observed,pool,[],list(range(len(pool))),method)[0]]
    def pick(k):
        return tuple(vincent[k]['x']) if vincent[k] else pool[0]
    picks=dict(shuffled=pool[0],distance=simple('distance'),projection=simple('projection'),
               disagreement=pick('next_inquiry'),vincent=pick('coverage_probe'),
               untargeted=max(new['scores'],key=lambda s:s['all_unseen'])['x'],
               julius=new['choice'] or pool[0])
    require(all(x in pool for x in picks.values()),'illegal probe')
    return dict(picks=picks,challenge=new,
                fallback=dict(disagreement=not vincent['next_inquiry'],
                              vincent=not vincent['coverage_probe'],julius=not new['choice']))

def trial(seed,layout,paths):
    d,prior,truth=generate(seed,layout)
    with tempfile.TemporaryDirectory() as tmp:
        cmd=[sys.executable,'-I','-B','-S']
        v=json.loads(subprocess.check_output(cmd+[ROOT/'interaction.py','vincent',paths['vincent']],
                     input=canonical(d),cwd=tmp,timeout=60))
        with subprocess.Popen(cmd+[ROOT/'monitor6.py',paths['zero']],cwd=tmp,stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as p:
            def ask(x):
                p.stdin.write(canonical(x)+b'\n')
                p.stdin.flush()
                return json.loads(p.stdout.readline())
            timer=threading.Timer(60,p.kill)
            timer.start()
            try:
                first=ask(dict(d,**prior))
                frozen=plan(d,first,v)
                seal=fingerprint([d,first,v,frozen])
                probes={}
                cases={}
                for world in WORLDS:
                    routes={}
                    for arm,x in frozen['picks'].items():
                        y=truth(x,world)
                        key=str(d['pool'].index(x))+'-'+str(y)
                        if key not in probes:
                            probes[key]=dict(x=x,y=y,**ask([x,y]))
                        routes[arm]=key
                    cases[world]=dict(routes=routes,labels=[truth(t,world) for t in d['target']])
                p.stdin.close()
                require(p.wait(timeout=10)==0,'worker failed')
            finally:
                timer.cancel()
                if p.poll() is None:p.kill()
    return dict(seed=seed,layout=layout,zero=first,vincent=v,plan=frozen,seal=seal,
                probes=probes,cases=cases)

def run(paths,backwards=False):
    jobs=[(s,l) for s in SEEDS for l in LAYOUTS]
    if backwards:jobs.reverse()
    with ThreadPoolExecutor(4) as ex:
        rows=list(ex.map(lambda job:trial(*job,paths),jobs))
    if backwards:rows.reverse()
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('archives',nargs=2)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--reverse',action='store_true')
    args=p.parse_args()
    require(not args.out.exists(),'fresh output required')
    with parents(args.archives) as paths:rows=run(paths,args.reverse)
    with args.out.open('xb') as f:f.write(gzip.compress(canonical(rows),mtime=0))
    print(sys.version.split()[0],len(rows),fingerprint(rows))
