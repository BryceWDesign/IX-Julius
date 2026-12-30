"""Inference-only process. No grader key path or expected output is accepted."""
import json,sys,time
from pathlib import Path
from tempfile import TemporaryDirectory
def main():
    root=Path(sys.argv[1]);sys.path.insert(0,str(root));arm=sys.argv[3]
    job=json.load(sys.stdin)
    if set(job)-{'id','kind','train','targets','transfer','messages'}:raise ValueError('unexpected input field')
    t=time.monotonic();domain=job['kind']
    from julius.unified_store import read_state
    cp=Path(sys.argv[2]);lib=read_state(cp)['expansion']['library']
    try:
        if domain=='dialogue':
            from julius.conversation import Conversations
            with TemporaryDirectory() as d:
                c=Conversations(Path(d)/'chat.db',unified=cp);s=c.call({'op':'new'})
                for m in job['messages']:s=c.call({'op':'send','id':s['id'],'revision':len(s['turns']),'text':m})
                r={'turns':s['turns']}
        elif arm=='new':
            from julius.understanding import solve,reuse
            r=solve(domain,job['train'],job['targets'],lib)
            r['predictions']=[v['answer'] for v in r['predictions']]
            if job.get('transfer'):
                z=reuse(r['model'],job['transfer'])
                r['transfer']=[v['answer'] for v in z['predictions']];r['transfer_diagnostics']=z
        elif domain=='relational':r={'status':'unsupported','reason':'no Level 6 relational induction mission'}
        else:
            # Lower-level Level 6 adaptive primitive, not strict interface.
            from julius.expansion_programs import solve,predict
            rows=job['train'];xs=job['targets']
            schema=[len(rows[0][0])] if domain=='numeric' else sorted({v for a,b in rows for g in (a,b) for line in g for v in line})
            fit=solve(domain,schema,rows,lib,'adaptive',14000);models=fit.pop('models')
            r=dict(predictions=[predict(domain,models,x) for x in xs],search=fit,hypothesis_count=len(models))
            if job.get('transfer'):r['transfer']=[predict(domain,models,x) for x in job['transfer']]
    except ValueError as e:r={'status':'unsupported','reason':str(e)}
    except Exception as e:r={'status':'error','reason':type(e).__name__+': '+str(e)}
    r['elapsed_seconds']=round(time.monotonic()-t,6);print(json.dumps(r,allow_nan=False))
if __name__=='__main__':main()
