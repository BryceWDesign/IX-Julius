"""Reconstruct every charge from precommitted plans and native evidence."""
import gzip,json
from collections import Counter,defaultdict
from copy import deepcopy
from pathlib import Path
from julius.core import require,canonical,fingerprint
from julius.router import ARMS,PRICES,LABEL,CPU_MS,select,probe
from worlds7 import SEEDS,LAYOUTS,WORLDS,generate

ROOT=Path(__file__).resolve().parent
MODEL=json.loads((ROOT/'model7.json').read_bytes())
KEYS=(*ARMS,*PRICES)

def load(path):
    return json.loads(gzip.decompress((ROOT/path).read_bytes()))

def semantic(rows):
    copy=deepcopy(rows)
    for r in copy:
        del r['seal']
        for a in r['plans'].values():del a['cpu_ns']
        for o in r['observations'].values():del o['monitor_ns']
    return fingerprint(copy)

def check(r):
    d,_,truth=generate(r['seed'],r['layout'])
    z,plans,obs=r['zero'],r['plans'],r['observations']
    require(r['seal']==fingerprint([d,z,plans]),'seal')
    require(set(plans)==set(KEYS) and set(r['routes'])==set(WORLDS),'inventory')
    xs=[x for x,_ in d['train']+d['audit']]+d['pool']+d['target']
    base=[truth(x,'stable') for x in xs]
    require(z['pre']==dict(values=base,calls=128,reads=192),'pre')
    require(any(f[:2]==['call',z['parent']] for f in z['program']['features']),'missing dependency')
    used=set()
    for k,a in plans.items():
        require(type(a['cpu_ns']) is int and a['cpu_ns']>0,'timer')
        if k in PRICES:
            decision=select(MODEL,d['pool'],d['target'],k)
            require(a==dict(decision,x=plans[decision['arm']]['x'],cpu_ns=a['cpu_ns']),'routing')
        else:
            require(a['arm']==k,'fixed')
            if k!='vincent':require(canonical(a['x'])==canonical(probe(k,d,base)),'choice')
        require((a['x'] is None)==(a['arm']=='skip'),'skip')
        for w,route in r['routes'].items():
            require(set(route)==set(KEYS),'missing route')
            if a['x'] is None:
                require(route[k] is None,'skip observation')
                continue
            x=tuple(a['x'])
            require(x in d['pool'],'scope')
            y=truth(x,w)
            key=str(d['pool'].index(x))+'-'+str(y)
            require(route[k]==key,'label')
            used.add(key)
            o=obs[key]
            expected=truth(x,'stable')
            blocked=y!=expected
            post=dict(values=[None]*8,calls=0,reads=0) if blocked else dict(values=base[-8:],calls=16,reads=24)
            require(type(o['monitor_ns']) is int and o['monitor_ns']>0,'monitor clock')
            require(o==dict(x=list(x),y=y,expected=expected,blocked=blocked,post=post,monitor_ns=o['monitor_ns']),'monitor')
    require(used==set(obs),'unmatched evidence')
    return d,truth

def charge(c,p):
    amount=c['wrong']*p+c['held']+LABEL*c['labels']
    return dict(c,without_cpu=amount,loss=round(amount+CPU_MS*c['ns']/1e6,8))

def report(rows):
    require([(r['seed'],r['layout']) for r in rows]==[(s,l) for s in SEEDS for l in LAYOUTS],'jobs')
    buckets=defaultdict(lambda:defaultdict(Counter))
    for r in rows:
        d,truth=check(r)
        for w,routes in r['routes'].items():
            for k,key in routes.items():
                a=r['plans'][k]
                o=r['observations'].get(key)
                blocked=bool(o and o['blocked'])
                base=r['zero']['pre']['values'][-8:]
                actual=o['post']['values'] if o else base
                c=Counter(labels=int(bool(o)),withdrawals=int(blocked),ns=a['cpu_ns']+(o['monitor_ns'] if o else 0))
                for x,v,b in zip(d['target'],actual,base,strict=True):
                    y=truth(x,w)
                    local=blocked and sum(i!=j for i,j in zip(x,o['x'],strict=True))<=1
                    c['held' if v is None else 'correct' if y==v else 'wrong']+=1
                    c['local_held' if local else 'local_correct' if y==b else 'local_wrong']+=1
                    c['held_correct']+=int(v is None and y==b)
                for group in ['total',w,r['layout'],r['seed']]:buckets[group][k].update(c)
    out=dict(semantic=semantic(rows),monitor_runs=sum(len(r['observations']) for r in rows))
    for price,p in PRICES.items():
        def table(g,drop=None):
            return {k:charge(buckets[g][k] if drop is None else buckets[g][k]-buckets[drop][k],p)
                    for k in (*ARMS,price)}
        def margin(t):return round(min(t[k]['loss'] for k in ARMS)-t[price]['loss'],8)
        totals=table('total')
        margins=[margin(table('total',s)) for s in SEEDS]
        out[price]=dict(total=totals,prior_best=min(ARMS,key=lambda k:sum(MODEL['loss'][price][k])),
            choices=Counter(r['plans'][price]['arm'] for r in rows),
            breakdown={g:table(g) for g in (*LAYOUTS,*WORLDS)},margin=margin(totals),
            omitted_seed_margin=dict(zip(map(str,SEEDS),margins)),passes=min(margins+[margin(totals)])>0)
    return out

if __name__=='__main__':
    results={f:report(load(f)) for f in ('live7.gz','reverse7.gz')}
    require(len({r['semantic'] for r in results.values()})==1,'order drift')
    print(json.dumps(results,sort_keys=True,indent=2))
