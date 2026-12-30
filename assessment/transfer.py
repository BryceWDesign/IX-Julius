"""Targeted transfer: frozen acquired operator families, newly generated targets.
Not a broad benchmark. The rules were chosen from the acquired library, not test labels.
"""
import argparse,json,random,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from run import dump,sha,verify_root,worker,summarize,HERE

def generate(seed):
    rng=random.Random(seed);pub=[];keys={}
    def add(name,kind,xs,fn,n):
        i=f"fresh/{name}/{len(pub):03}"
        pub.append(dict(id=i,kind=kind,train=[[x,fn(x)] for x in xs[:n]],targets=xs[n:]))
        keys[i]=dict(family=name,expected=[fn(x) for x in xs[n:]])
    for name,fn in [
        ("distance_plus_third",lambda x:abs(x[0]-x[1])+x[2]),
        ("squared_distance_plus_third",lambda x:(x[0]-x[1])**2+x[2]),
        ("squared_distance_times_third",lambda x:(x[0]-x[1])**2*x[2]),
        ("distance_of_distance",lambda x:abs(abs(x[0]-x[1])-x[2])),
    ]:
        for _ in range(8):
            xs=[]
            while len(xs)<18:
                x=[rng.randint(-15,15) for _ in range(3)]
                if x not in xs:xs.append(x)
            add(name,"numeric",xs,fn,12)
    return pub,keys

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--system-root",type=Path,required=True)
    p.add_argument("--checkpoint",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--seed",type=int,required=True)
    a=p.parse_args();root=a.system_root.resolve();cp=a.checkpoint.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    if (out/"protocol.json").exists():raise ValueError("fresh output directory required")
    pub,keys=generate(a.seed);dump(out/"public-inputs.json",pub);dump(out/"grader-keys.json",keys)
    dump(out/"protocol.json",dict(system=verify_root(root),seed=a.seed,checkpoint_sha256=sha(cp),public_sha256=sha(out/"public-inputs.json"),
          key_sha256=sha(out/"grader-keys.json"),worker_sha256=sha(HERE/"worker.py"),generator_sha256=sha(HERE/"transfer.py"),
          case_count=len(pub),scope="targeted transfer from observed acquired macro families; not selected from broad benchmark scores; no tuning on targets"))
    t=time.monotonic()
    with ThreadPoolExecutor(max_workers=6) as pool:
        res=list(pool.map(lambda j:worker(j,root,cp,45),pub))
    dump(out/"raw-results.json",res);s=summarize(res,keys)
    dump(out/"scored-results.json",res);dump(out/"summary.json",dict(scores=s,elapsed_seconds=round(time.monotonic()-t,3)))
    print(json.dumps(s,sort_keys=True))
if __name__=="__main__":main()
