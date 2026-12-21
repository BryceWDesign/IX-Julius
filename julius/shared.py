"""Two native readers of the same bounded evidence graph. No evaluator access."""
from copy import deepcopy
from .core import require
from .memory import Memory
from .router import probe


def start(context, data):
    mem = Memory(*context)
    ids = [mem.record('observation','host',x,y) for x,y in data['train']+data['audit']]
    require(len(set(ids))==44,'training inventory')
    return mem,ids


def schedule(data, first):
    require(first in data['pool'],'illegal first query')
    remaining = [x for x in data['pool'] if x!=first]
    second = probe('kernel',dict(data,pool=remaining),None)
    return first,second


def ingest(mem, context, ids, observations, eligible):
    seen = set()
    for x,y in observations:
        require(x in eligible and x not in seen and len(seen)<2,'probe grant')
        seen.add(x)
        ids.append(mem.record('observation','host',x,y))
        mem = Memory.restore(mem.dump(),context,mem.head)
    return mem


def combine(mem, ids, target, report):
    require(len(report['zero'])==len(report['vincent'])==len(target)==8,'target batch')
    final,claims = [],[]
    for x,z,v in zip(target,report['zero'],report['vincent'],strict=True):
        pair = []
        for owner,y in [('zero',z),('vincent',v)]:
            if y is not None:
                pair.append(mem.record('prediction',owner,x,y,ids))
        claims.extend(pair)
        if len(pair)==2 and z==v:
            k = mem.record('prediction','julius',x,z,pair)
            claims.append(k)
            view = mem.recall(x,predictions=True)
            require(mem.roots(k)==set(ids) and view['sources']==['host'] and view['roots']==sorted(ids),'origin')
            final.append(view['value'])
        else:
            final.append(None)
    return final,claims


class Readers:
    def __init__(self, prior, mem, ids):
        from ix_zero.lifecycle_v10 import Lifecycle
        self.base = Lifecycle()
        def fit(name,training,audit):
            def batch(prefix,rows):
                return [self.grant(prefix+str(i),x,y) for i,(x,y) in enumerate(rows)]
            return self.base.acquire_round({name:(len(training[0][0])//3,
                batch(name+'t',training),batch(name+'a',audit))})[name]
        a = fit('A',prior['source'],prior['validation'])
        rows = [mem.observation(i) for i in ids]
        b = fit('B',rows[:40],rows[40:])
        self.parent,self.child = a['tool']['identity'],b['tool']['identity']
        require(any(f[0]=='call' and f[1]==self.parent for f in b['program']['features']),'no nested tool')
        self.base_ids = tuple(ids)

    @staticmethod
    def grant(tag,x,y=None):
        from ix_zero.lifecycle_v10 import Grant
        return Grant(tag,len(x)//3,lambda i,j:x[3*i+j],None if y is None else lambda:y)

    @staticmethod
    def vincent(mem,ids,target,pool):
        from vincent.factorization import investigate_factorization
        rows = [dict(x=x,y=y) for x,y in map(mem.observation,ids)]
        return investigate_factorization(dict(factorization=dict(channels=6,observations=rows[:40],
            audit=rows[40:],queries=target,eligible=pool,coverage_order=3)))

    def read(self,mem,ids,target):
        require(tuple(ids[:44])==self.base_ids,'base context changed')
        model = deepcopy(self.base)
        checks = []
        for i,key in enumerate(ids[44:]):
            r = model.monitor('B',self.grant('monitor'+str(i),*mem.observation(key)))
            checks.append([r['value'],self.child in r['blocked']])
        zero = [model.predict('B',self.grant('query'+str(i),x))['value'] for i,x in enumerate(target)]
        v = self.vincent(mem,ids,target,[])
        return dict(zero=zero,checks=checks,vincent=[p['audited'] for p in v['predictions']],
                    audit=v['audit_pass'],fits=v['fit_count'])
