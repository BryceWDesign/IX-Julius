"""Verify actual unified mission dispatch using only previously committed public inputs."""
import argparse,json,shutil,subprocess,sys,tempfile,time
from pathlib import Path
from run import dump,sha,classify,summarize,verify_root

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--system-root",type=Path,required=True);p.add_argument("--checkpoint",type=Path,required=True)
    p.add_argument("--experiment",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();root=a.system_root.resolve();checkpoint=a.checkpoint.resolve();out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    pub=a.experiment/"public-inputs.json";key=a.experiment/"grader-keys.json"
    protocol=json.loads((a.experiment/"protocol.json").read_text())
    if sha(pub)!=protocol["public_sha256"] or sha(key)!=protocol["key_sha256"] or sha(checkpoint)!=protocol["checkpoint_sha256"]:
        raise ValueError("experiment integrity mismatch")
    cases=[j for j in json.loads(pub.read_text()) if j["id"].startswith("fresh/")]
    dump(out/"protocol.json",dict(system=verify_root(root),source_public_sha256=sha(pub),source_grader_sha256=sha(key),
                                   checkpoint_sha256=sha(checkpoint),tasks=len(cases),batch_limit=64,
                                   scoring="all submitted target outputs exact, same frozen checkpoint copy per batch"))
    start=time.monotonic();results=[]
    def cli(*args):
        r=subprocess.run([sys.executable,"-I","-B","-c",
                          "import sys;sys.path.insert(0,sys.argv[1]);from run_unified import main;main(sys.argv[2:])",
                          str(root),*map(str,args)],cwd=tmp,text=True,capture_output=True,timeout=240)
        if r.returncode:raise RuntimeError(r.stderr)
        return json.loads(r.stdout)
    for b in range(0,len(cases),64):
        batch=cases[b:b+64]
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"copy.db";shutil.copyfile(checkpoint,db)
            requests=[dict(id=f"case{i}",kind="synthesis",domain=j["kind"],train=j["train"],targets=j["targets"]) for i,j in enumerate(batch)]
            req=Path(tmp)/"missions.json";dump(req,requests)
            cli("submit",db,req)
            status=cli("run",db,"--steps",len(batch),"--seconds",180,"--until-missions")
            dump(out/f"batch-{b}-status.json",status)
            missions=cli("results",db)
            dump(out/f"batch-{b}-missions.json",missions)
            for i,j in enumerate(batch):
                m=missions[f"case{i}"];v=m["result"]
                r={"predictions":[p["answer"] for p in v["predictions"]],"receipt":m["receipt"],"matching_models":v["matching_models"]} if v else {"status":"timeout"}
                results.append(dict(id=j["id"],arms={"unified_mission":r}))
    keys=json.loads(key.read_text());summary=summarize(results,keys)
    dump(out/"scored-results.json",results);dump(out/"summary.json",dict(elapsed_seconds=round(time.monotonic()-start,3),scores=summary))
    print(json.dumps(summary["fresh"],sort_keys=True))
if __name__=="__main__":main()
