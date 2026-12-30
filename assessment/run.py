"""Frozen-system evaluation. Grader sends only public inputs to separate workers."""
import argparse
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib,json,os,re,subprocess,sys,tempfile,time,zipfile
from pathlib import Path
from cases import fresh

HERE=Path(__file__).resolve().parent
ARMS={"arc1":("identity","native_strict","native_direct","zero","vincent","vincent_full"),
      "arc2":("identity","native_strict","native_direct","zero","vincent","vincent_full"),
      "fresh":("control","native","generic","adaptive"),"dialogue":("unified_dialogue",)}
def dump(path,obj):
    path.write_text(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n",encoding="utf-8")
def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1048576),b""):h.update(chunk)
    return h.hexdigest()
def verify_root(root):
    # Use the same canonical path basis for the root and its resolved members.
    root=Path(root).resolve(strict=True)
    m=root/"SHA256SUMS"; seen=set()
    for line in m.read_text().splitlines():
        digest,name=line.split("  ",1)
        entry=root/name;path=entry.resolve()
        if not path.is_relative_to(root) or name in seen or entry.is_symlink() or not path.is_file() or sha(path)!=digest:
            raise ValueError("manifest mismatch: "+name)
        seen.add(name)
    actual={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() and not {".git","__pycache__"}.intersection(p.relative_to(root).parts)}
    if actual != seen | {"SHA256SUMS"}:raise ValueError("unindexed or missing files")
    return {"manifest_sha256":sha(m),"verified_files":len(seen)}
def arc_tasks(path,category="arc1"):
    if category not in ("arc1","arc2"):raise ValueError("unsupported static benchmark")
    public=[];keys={}
    with zipfile.ZipFile(path) as z:
        names=sorted(n for n in z.namelist() if n.startswith("data/evaluation/") and n.endswith(".json"))
        count=400 if category=="arc1" else 120
        if len(names)!=count or len(set(names))!=count:raise ValueError(f"expected complete public {category} evaluation split ({count})")
        for n in names:
            raw=z.read(n);task=json.loads(raw);i=category+"/"+Path(n).stem
            public.append(dict(id=i,kind="grid",train=[[r["input"],r["output"]] for r in task["train"]],
                               targets=[r["input"] for r in task["test"]]))
            keys[i]=dict(family=category+"_public",expected=[r["output"] for r in task["test"]],task_sha256=hashlib.sha256(raw).hexdigest())
    return public,keys
def worker(job,root,checkpoint,timeout):
    start=time.monotonic();rows={};err="";timed=False
    try:
        with tempfile.TemporaryDirectory() as d:
            p=subprocess.run([sys.executable,"-I","-B",str(HERE/"worker.py"),str(root),str(checkpoint)],
                input=json.dumps(job),text=True,capture_output=True,cwd=d,timeout=timeout,
                env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"))
        raw=p.stdout;err=p.stderr;exitcode=p.returncode
    except subprocess.TimeoutExpired as e:
        raw=e.stdout or "";err=e.stderr or "";exitcode=None;timed=True
        if isinstance(raw,bytes):raw=raw.decode(errors="replace")
        if isinstance(err,bytes):err=err.decode(errors="replace")
    for line in raw.splitlines():
        try:
            r=json.loads(line);rows[r["arm"]]=r
        except (ValueError,KeyError):err+="\nUnparseable child output: "+line
    category=job["id"].split("/")[0]
    if category in ("arc1","arc2"):
        rows["identity"]={"predictions":job["targets"]}
        if "vincent" in rows:
            r=rows["vincent"]
            rows["vincent_full"]={"predictions":r["full"]} if "full" in r else {"status":r.get("status","error"),"reason":r.get("reason","no full prediction")}
    elif category=="fresh":
        rows["control"]={"predictions":job["targets"] if job["kind"]=="grid" else [job["train"][-1][1]]*len(job["targets"])}
    for arm in ARMS[category]:
        if arm not in rows:rows[arm]={"status":"timeout" if timed else "error","reason":"no result from worker"}
    return dict(id=job["id"],arms=rows,stderr=err,exitcode=exitcode,elapsed_seconds=round(time.monotonic()-start,6))
def classify(record,key):
    if "expected" not in key:
        turns=record.get("turns",[])
        if not turns:return [record.get("status","error")]
        a=turns[-1]
        if key["states"]:return ["correct" if a.get("status") in key["states"] else "wrong"]
        if a.get("status") in ("unknown","ambiguous","disputed","withheld"):return ["abstain"]
        return ["correct" if re.search(key["pattern"],a.get("text",""),re.I) else "wrong"]
    expected=key["expected"];p=record.get("predictions")
    if p is None:return [record.get("status","error") if record.get("status") in ("unsupported","timeout","error") else "error"]*len(expected)
    if len(p)!=len(expected):return ["error"]*len(expected)
    return ["abstain" if a is None else "correct" if a==b else "wrong" for a,b in zip(p,expected)]
def summarize(results,keys):
    counters=defaultdict(Counter)
    for r in results:
        key=keys[r["id"]];cat=r["id"].split("/")[0]
        for arm,data in r["arms"].items():
            states=classify(data,key);data["scores"]=states
            for label in (cat,cat+"/"+key["family"]):
                c=counters[(label,arm)];c.update(states);c["tasks"]+=1;c["exact_tasks"]+=int(all(s=="correct" for s in states));c["targets"]+=len(states)
    out={}
    for (label,arm),c in sorted(counters.items()):
        out.setdefault(label,{})[arm]=dict(c)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--system-root",type=Path,required=True);p.add_argument("--checkpoint",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True);p.add_argument("--seed",type=int,required=True)
    p.add_argument("--arc-zip",type=Path);p.add_argument("--arc2-zip",type=Path);p.add_argument("--workers",type=int,default=6);p.add_argument("--timeout",type=int,default=45)
    a=p.parse_args();root=a.system_root.resolve();checkpoint=a.checkpoint.resolve();out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    if not 1<=a.workers<=12 or a.timeout<1:raise ValueError("invalid worker bounds")
    if (out/"protocol.json").exists():raise ValueError("choose a fresh output directory")
    integrity=verify_root(root);public,keys=fresh(a.seed)
    if a.arc_zip:
        pub,k=arc_tasks(a.arc_zip);public+=pub;keys.update(k)
    if a.arc2_zip:
        pub,k=arc_tasks(a.arc2_zip,"arc2");public+=pub;keys.update(k)
    dump(out/"public-inputs.json",public);dump(out/"grader-keys.json",keys)
    protocol=dict(version=1,seed=a.seed,system=integrity,checkpoint_sha256=sha(checkpoint),arc_sha256=sha(a.arc_zip) if a.arc_zip else None,
                  arc2_sha256=sha(a.arc2_zip) if a.arc2_zip else None,public_sha256=sha(out/"public-inputs.json"),key_sha256=sha(out/"grader-keys.json"),
                  cases=dict(Counter(j["id"].split("/")[0] for j in public)),workers=a.workers,timeout_per_case_seconds=a.timeout,
                  scoring="one answer per target; all targets exact for task; dialogue last-turn fixed rubric; no retry/tuning",
                  caveat="public ARC archive was bundled in prior releases; no private benchmark or contamination-free assertion",
                  worker_sha256=sha(HERE/"worker.py"),grader_sha256=sha(HERE/"run.py"),generator_sha256=sha(HERE/"cases.py"))
    dump(out/"protocol.json",protocol)
    started=time.monotonic();results=[]
    with (out/"raw-predictions.jsonl").open("w",encoding="utf-8") as f, ThreadPoolExecutor(max_workers=a.workers) as pool:
        futures={pool.submit(worker,j,root,checkpoint,a.timeout):j["id"] for j in public}
        for i,future in enumerate(as_completed(futures),1):
            result=future.result();results.append(result);f.write(json.dumps(result,allow_nan=False)+"\n");f.flush()
            if i%25==0 or i==len(public):print(f"{i}/{len(public)} completed; {time.monotonic()-started:.1f}s",flush=True)
    results.sort(key=lambda r:r["id"])
    summary=summarize(results,keys);dump(out/"scored-results.json",results)
    dump(out/"summary.json",dict(elapsed_seconds=round(time.monotonic()-started,3),scores=summary))
    print(json.dumps({k:v for k,v in summary.items() if "/" not in k},sort_keys=True),flush=True)
if __name__=="__main__":main()
