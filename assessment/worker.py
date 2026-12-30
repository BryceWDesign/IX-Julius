"""Inference-only child process. Receives JSON on stdin, never grader keys."""
import json
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

def emit(arm, func):
    t=time.monotonic()
    try:
        result=func()
        if isinstance(result,dict):
            out=result
        else:
            out={"predictions":result}
        out=dict(out,arm=arm,elapsed_seconds=round(time.monotonic()-t,6))
    except (ValueError, TypeError, KeyError, IndexError) as e:
        out=dict(arm=arm,status="unsupported" if isinstance(e,ValueError) else "error",
                 reason=type(e).__name__+": "+str(e),elapsed_seconds=round(time.monotonic()-t,6))
    except Exception as e:
        out=dict(arm=arm,status="error",reason=type(e).__name__+": "+str(e),elapsed_seconds=round(time.monotonic()-t,6))
    print(json.dumps(out,allow_nan=False),flush=True)

def main():
    root=Path(sys.argv[1]).resolve()
    sys.path.insert(0,str(root))
    job=json.load(sys.stdin)
    if set(job)-{"id","kind","train","targets","messages"}:
        raise ValueError("unexpected input fields")
    kind=job["kind"]
    if kind=="dialogue":
        from julius.conversation import Conversations
        def dialogue():
            with TemporaryDirectory() as d:
                c=Conversations(Path(d)/"chat.db",unified=sys.argv[2])
                s=c.call({"op":"new"})
                for message in job["messages"]:
                    s=c.call({"op":"send","id":s["id"],"revision":len(s["turns"]),"text":message})
                return {"turns":s["turns"]}
        emit("unified_dialogue",dialogue)
        return
    from julius.expansion_programs import solve,predict
    from julius.asc_world import normalize
    from julius.core import canonical
    rows=job["train"];xs=job["targets"]
    schema=[len(rows[0][0])] if kind=="numeric" else sorted({v for a,b in rows for g in (a,b) for r in g for v in r})
    def supported():
        try:
            if not 4<=len(rows)<=64 or not 1<=len(xs)<=64:
                raise ValueError("strict CLI requires 4-64 demonstrations")
            seen=set()
            for a,b in rows:
                key=canonical(normalize(kind,a));normalize(kind,b,True)
                if key in seen:raise ValueError("duplicate demonstrations")
                seen.add(key)
            for x in xs:normalize(kind,x)
            return True,""
        except ValueError as e:return False,str(e)
    def native(mode,library=()):
        info=solve(kind,schema,rows,library,mode,14000)
        models=info.pop("models")
        return dict(info,matching_models=len(models),predictions=[predict(kind,models,x) for x in xs])
    strict,reason=supported()
    if job["id"].split("/")[0] in ("arc1","arc2"):
        if strict:
            emit("native_strict",lambda:native("native"))
        else:
            emit("native_strict",lambda:{"status":"unsupported","reason":reason})
        emit("native_direct",lambda:native("native"))
        def zero():
            sys.path.insert(0,str(root/"vendor/IX-Zero-main"))
            from ix_zero.arc_eval import solve as zsolve
            return zsolve(rows,xs)
        emit("zero",zero)
        def vincent():
            sys.path.insert(0,str(root/"vendor/IX-Vincent-main"))
            from vincent.spatial import investigate_spatial
            r=investigate_spatial({"spatial":{"train":[{"input":a,"output":b} for a,b in rows],"queries":xs}})
            return {"status":r["status"],"predictions":[p["preferred"] for p in r["expanded"]["predictions"]],
                    "full":[p["full"] for p in r["expanded"]["predictions"]],
                    "attempted_programs":r["attempted_programs"],"fitting_programs":r["fitting_programs"]}
        emit("vincent",vincent)
    else:
        from julius.unified_store import read_state
        lib=read_state(Path(sys.argv[2]))["expansion"]["library"]
        if not strict:raise ValueError("fresh task violated published interface: "+reason)
        emit("native",lambda:native("native"))
        emit("generic",lambda:native("generic"))
        emit("adaptive",lambda:native("adaptive",lib))

if __name__=="__main__":main()
