"""Committed input-separated evaluation, fixed prior public cases plus new tasks."""
import argparse,json,hashlib,os,subprocess,sys,tempfile,time
from pathlib import Path
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor,as_completed
from cases import generate
HERE=Path(__file__).resolve().parent
def dump(p,obj):p.write_text(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n',encoding='utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run_job(job,root,cp,arm,timeout):
    try:
        with tempfile.TemporaryDirectory() as d:
            p=subprocess.run([sys.executable,'-I','-B',str(HERE/'worker.py'),str(root),str(cp),arm],
                 input=json.dumps(job),text=True,capture_output=True,cwd=d,timeout=timeout)
        if p.returncode!=0:return {'status':'error','reason':p.stderr[-2000:]}
        return json.loads(p.stdout)
    except subprocess.TimeoutExpired:return {'status':'timeout'}
    except ValueError as e:return {'status':'error','reason':str(e)}
def score_outputs(r,expected,field='predictions'):
    if field not in r:return [r.get('status','error') if r.get('status') in ('unsupported','error','timeout') else 'error']*len(expected)
    values=r[field]
    if len(values)!=len(expected):return ['error']*len(expected)
    return ['abstain' if a is None else 'correct' if a==b else 'wrong' for a,b in zip(values,expected)]
def dialogue_score(r,k):
    if not r.get('turns'):return r.get('status','error')
    last=r['turns'][-1]
    if 'answer' in k:
        if last.get('status')==k['status'] and last.get('answer')==k['answer']:return 'correct'
        if k['status']=='recorded' and 'answer' not in last:
            # Older native replies may express an answer in text.
            import re
            text=last.get('text','').strip().casefold()
            if type(k['answer']) is bool and re.match(r'^yes\b' if k['answer'] else r'^no\b',text):return 'correct'
            if type(k['answer']) is str and re.search(r'\b'+re.escape(k['answer'])+r'\b',text):return 'correct'
        return 'abstain' if last.get('status') in ('unknown','ambiguous','withheld') else 'wrong'
    # Preserve Level 6 automatic rubric. Independent manual review follows.
    import re
    if k['states']:return 'correct' if last.get('status') in k['states'] else 'wrong'
    if last.get('status') in ('unknown','ambiguous','disputed','withheld'):return 'abstain'
    return 'correct' if re.search(k['pattern'],last.get('text',''),re.I) else 'wrong'
def counters(rows,keys):
    total=defaultdict(Counter)
    for row in rows:
        i=row['id'];key=keys[i];r=row['result'];arm=row['arm']
        cat='/'.join(i.split('/')[:2]) if i.startswith('novel/') else i.split('/')[0]
        states=[dialogue_score(r,key)] if 'expected' not in key else score_outputs(r,key['expected'])
        row['scores']=states
        for label in (cat,cat+'/'+key['family']):
            c=total[(label,arm)];c.update(states);c['tasks']+=1;c['targets']+=len(states);c['exact_tasks']+=int(all(s=='correct' for s in states))
            if 'transfer' in key:
                ss=score_outputs(r,key['transfer'],'transfer');row['transfer_scores']=ss
                c.update({'transfer_'+k:v for k,v in Counter(ss).items()});c['transfer_targets']+=len(ss);c['transfer_exact_tasks']+=int(all(s=='correct' for s in ss))
    out={}
    for (label,arm),c in sorted(total.items()):out.setdefault(label,{})[arm]=dict(c)
    return out
def main():
    p=argparse.ArgumentParser();p.add_argument('--new-root',type=Path,required=True);p.add_argument('--old-root',type=Path,required=True)
    p.add_argument('--checkpoint',type=Path,required=True);p.add_argument('--prior',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--seed',type=int,required=True);p.add_argument('--workers',type=int,default=8);p.add_argument('--timeout',type=int,default=45)
    a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    nr=a.new_root.resolve();old=a.old_root.resolve();cp=a.checkpoint.resolve()
    pr=a.prior.resolve();proto=json.loads((pr/'protocol.json').read_text())
    assert sha(pr/'public-inputs.json')==proto['public_sha256'] and sha(pr/'grader-keys.json')==proto['key_sha256']
    jobs,keys=generate(a.seed)
    fixed=json.loads((pr/'public-inputs.json').read_text());keys.update(json.loads((pr/'grader-keys.json').read_text()))
    jobs+=fixed
    dump(out/'public-inputs.json',jobs);dump(out/'grader-keys.json',keys)
    srcs={p.relative_to(nr).as_posix():sha(p) for p in sorted((nr/'julius').glob('understanding*.py'))}
    srcs.update({p:sha(nr/p) for p in ('julius/unified.py','julius/conversation.py','run_understanding.py')})
    protocol=dict(seed=a.seed,public_sha256=sha(out/'public-inputs.json'),key_sha256=sha(out/'grader-keys.json'),
        fixed_public_sha256=proto['public_sha256'],fixed_key_sha256=proto['key_sha256'],checkpoint_sha256=sha(cp),
        baseline_manifest_sha256=sha(old/'SHA256SUMS'),learner_sha256=srcs,worker_sha256=sha(HERE/'worker.py'),generator_sha256=sha(HERE/'cases.py'),
        grader_sha256=sha(HERE/'run.py'),total_cases=len(jobs),timeout=a.timeout,workers=a.workers,
        scope='novel seed after code freeze, old public/assessment cases repeated; different search budgets and grammar; not official or private AGI score')
    dump(out/'protocol.json',protocol)
    start=time.monotonic();rows=[];tasks=[(j,'new',nr) for j in jobs]+[(j,'old',old) for j in jobs if j['id'].startswith('novel/')]
    with ThreadPoolExecutor(max_workers=a.workers) as ex,(out/'raw-predictions.jsonl').open('w') as f:
        work={ex.submit(run_job,j,root,cp,arm,a.timeout):(j['id'],arm) for j,arm,root in tasks}
        for n,future in enumerate(as_completed(work),1):
            ident,arm=work[future];r=dict(id=ident,arm=arm,result=future.result());rows.append(r);f.write(json.dumps(r,allow_nan=False)+'\n');f.flush()
            if n%50==0 or n==len(work):print(f'{n}/{len(work)} completed in {time.monotonic()-start:.1f}s',flush=True)
    rows.sort(key=lambda r:(r['id'],r['arm']));summary=counters(rows,keys)
    dump(out/'scored-results.json',rows);dump(out/'summary.json',dict(scores=summary,elapsed_seconds=round(time.monotonic()-start,3)))
    print(json.dumps({k:v for k,v in summary.items() if k in ('arc1','fresh','dialogue','novel/numeric','novel/grid','novel/relational','novel/dialogue')},sort_keys=True))
if __name__=='__main__':main()
