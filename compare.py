"""Verify fresh worker outputs against the pinned Study 04 records."""
import gzip,json,sys
from pathlib import Path
from collections import Counter,defaultdict
from julius.core import canonical,require,fingerprint
from julius.live import METHODS
from replay import fixtures,execute

def read(path):
    return json.loads(gzip.decompress(Path(path).read_bytes()))

def same(a,b,why):
    require(canonical(a)==canonical(b),why)

def compare(rows):
    saved=fixtures()
    require(len(rows)==len(saved)==218,'incomplete inventory')
    reverse=rows[0]['reverse']
    require(type(reverse) is bool,'order flag')
    order=list(range(len(rows)))
    if reverse:order.reverse()
    require([r['case'] for r in rows]==order,'case order')
    status=Counter()
    domains=defaultdict(Counter)
    calls=Counter()
    cpu=Counter()
    cases=views=targets=raw_count=0
    for actual in rows:
        i=actual['case']
        ref=saved[i]
        require(actual['reverse']==reverse,'order mismatch')
        n=len(ref['inputs'])
        idx=lambda j:n-1-j if reverse else j
        inv=lambda a:a[::-1] if reverse else a
        attempts=actual['attempts']
        require([a['arm'] for a in attempts]==sorted(ref['engines'],reverse=reverse),'dispatch order')
        require(set(actual['offers'])==set(ref['engines']),'offer inventory')
        grid=ref['domain']=='grids'
        packet=dict(domain=ref['domain'],training=[dict(input=x,output=y) if grid else dict(x=x,y=y)
                    for x,y in ref['training']],inputs=inv(ref['inputs']))
        for attempt in attempts:
            k=attempt['arm']
            require(attempt['status']=='accepted' and attempt['wall_ns']>0 and
                    0<=attempt['cpu']<float('inf'),'cost or failure')
            same(attempt['binding'],fingerprint([k,packet]),'request digest')
            same(inv(actual['offers'][k]),ref['offers'][k],f'forecast {i} {k}')
            same(attempt['work'],ref['work'][k],f'counter {i} {k}')
            raw_count+=n
            calls[k]+=1
            cpu[k]+=attempt['cpu']
        cases+=1
        require(set(actual['views'])==set(actual['choices'])==set(METHODS),'track inventory')
        for m in METHODS:
            got=actual['views'][m]
            expected=execute(ref,m)
            same(list(map(idx,actual['choices'][m])),ref['tracks'][m]['probes'],'probe choices')
            for k in ('context','engines','root'):same(got[k],expected[k],k)
            for k in ('work','calls','inputs','shared_labels','probes'):
                same(got['budget'][k],expected['budget'][k],k)
            same(got['budget']['cpu_seconds'],{a['arm']:a['cpu'] for a in attempts},'cost attribution')
            audit={arm:dict(passed=v['passed'],wrong=list(map(idx,v['wrong'])),
                            missing=list(map(idx,v['missing']))) for arm,v in got['audit'].items()}
            same(audit,expected['audit'],'audit reasons')
            decisions=[dict(d,index=idx(d['index'])) for d in got['decisions']]
            same(decisions,expected['decisions'],'final outputs')
            require([x[0] for x in got['events']]==['opened','frozen','sealed'],'lifecycle')
            for d in decisions:
                status[d['status']]+=1
                domains[ref['domain']][d['status']]+=1
            views+=1
            targets+=len(decisions)
    return dict(cases=cases,views=views,targets=targets,raw_values=raw_count,status=status,
                by_domain=domains,calls=calls,cpu_seconds=cpu,reversed=reverse)

if __name__=='__main__':
    for name in sys.argv[1:]:
        print(json.dumps(compare(read(name)),sort_keys=True,indent=2))
