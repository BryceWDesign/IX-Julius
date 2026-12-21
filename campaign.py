"""Fresh inference only. The comparison archive is read by a separate verifier."""
import argparse,sys,json,gzip
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from julius.core import canonical,require
from julius.live import Batch,parents
from tasks import tasks

def prepare(i,c,reverse=False):
    n=len(c['inputs'])
    idx=lambda role:[n-1-j if reverse else j for j in c[role]]
    return Batch(context=f's03-{i:03d}',domain=c['domain'],root='project-generator',
        training=list(zip(c['train'],c['training'],strict=True)),
        inputs=c['inputs'][::-1] if reverse else c['inputs'],
        audit=idx('audit'),pool=idx('pool'),targets=idx('target'))

def evaluate(i,c,paths,reverse=False):
    b=prepare(i,c,reverse)
    def reveal(method,allowed):
        require(all(e.phase.value=='frozen' or e.phase.value=='sealed' for e in b.episodes.values()),'early evidence')
        return {j:c['labels'][-1-j if reverse else j] for j in allowed}
    try:
        return dict(case=i,reverse=reverse,**b.run(paths,reveal,reverse=reverse))
    except Exception as exc:
        raise RuntimeError(f'case {i} failed, attempts={b.log}') from exc

def main():
    p=argparse.ArgumentParser()
    p.add_argument('archives',nargs=2)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--reverse',action='store_true')
    p.add_argument('--workers',type=int,default=4,choices=range(1,9))
    a=p.parse_args()
    require(not a.out.exists(),'use a fresh output path')
    items=list(enumerate(tasks()))
    if a.reverse:items.reverse()
    with parents(a.archives) as paths,ThreadPoolExecutor(a.workers) as pool:
        rows=list(pool.map(lambda pair:evaluate(*pair,paths,a.reverse),items))
    with a.out.open('xb') as f:f.write(gzip.compress(canonical(rows),mtime=0))
    print(sys.version.split()[0],len(rows),'batches',sum(len(r['attempts']) for r in rows),'dispatches')
if __name__=='__main__':main()
