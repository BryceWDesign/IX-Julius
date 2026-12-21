"""Verify stored evidence offline. Supply parent ZIPs for a fresh live run."""
import json,sys,tempfile,subprocess,hashlib
from pathlib import Path
from unittest.mock import patch
from compare import read,compare
from julius.core import canonical,require,fingerprint
from tasks import tasks
from campaign import evaluate
from controls import projection
from diagnostic import score

ROOT=Path(__file__).resolve().parent

def inspect(rows):
    stats=compare(rows)
    cases=list(tasks())
    for row in rows:
        i=row['case']
        actual=iter(row['attempts'])
        def recorded(arm,parent,packet):
            a=next(actual)
            require(a['arm']==arm and a['binding']==fingerprint([arm,packet]),'packet')
            return dict(binding=a['binding'],work=a['work'],cpu=a['cpu'],values=row['offers'][arm])
        with patch('julius.live.invoke',recorded):
            replay=evaluate(i,cases[i],{'zero':'.','vincent':'.'},row['reverse'])
        for key in ['views','choices','offers']:
            require(canonical(replay[key])==canonical(row[key]),'trace '+key)
    return stats

def check():
    for name in ['SHA256SUMS','protocol.sha256']:
        for line in (ROOT/name).read_text().splitlines():
            h,f=line.split('  ',1)
            require(hashlib.sha256((ROOT/f).read_bytes()).hexdigest()==h,f)
    for name in ['forward','reverse']:
        summary=inspect(read(ROOT/(name+'.json.gz')))
        print(name,summary['cases'],summary['raw_values'],summary['targets'],summary['status'],flush=True)
    d=json.loads((ROOT/'diagnostic.json').read_bytes())
    require(score(d['rows'])==d['summary'],'diagnostic drift')
    control=json.loads((ROOT/'controls.json').read_bytes())
    require(projection(d['rows'])==control['post_hoc_projection'],'projection')
    require(set(control['negative_controls'])=={'bits','numbers','grids'},'domains')
    for x in control['negative_controls'].values():
        require(all(x[k] is True for k in ['targets_invariant','audit_before_freeze_invariant',
                    'audit_after_freeze_changed']),'negative control')
    subprocess.run([sys.executable,'-B','-m','unittest','-v'],cwd=ROOT,check=True)

def live(paths):
    with tempfile.TemporaryDirectory() as temp:
        fresh=Path(temp)/'new.json.gz'
        cmd=[sys.executable,'-B']
        subprocess.run(cmd+[ROOT/'campaign.py',*paths,'--out',fresh],check=True)
        print('Fresh:',inspect(read(fresh)))
        for name in ['diagnostic','controls']:
            data=subprocess.check_output(cmd+[ROOT/(name+'.py'),*paths])
            require(json.loads(data)==json.loads((ROOT/(name+'.json')).read_bytes()),name)
            print(name,'live match')

if __name__=='__main__':
    check()
    if len(sys.argv)>1:live(sys.argv[1:])
