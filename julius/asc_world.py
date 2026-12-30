"""Host-side partition authority and an inert internal experiment environment."""
from functools import lru_cache
from random import Random
from .core import canonical, fingerprint, require
from .concepts import check, valid
from .asc_models import evaluate, freeze, fit, output

PARTS=('known','pool','audit','holdout')
KINDS=('numeric','grid','concept')
MAX_EXTERNAL=16
MAX_INTERNAL=16
MAX_ROWS=96


def normalize(kind,x,output_value=False):
    if kind=='numeric':
        if output_value:
            require(type(x) is int and abs(x)<=10**9,'numeric result')
            return x
        require(type(x) in (tuple,list) and 1<=len(x)<=3 and
                all(type(v) is int and abs(v)<=10000 for v in x),'numeric input')
        return list(x)
    if kind=='grid':
        require(type(x) in (list,tuple) and 1<=len(x)<=6 and
                type(x[0]) in (list,tuple) and 1<=len(x[0])<=6,'grid shape')
        require(all(type(r) in (list,tuple) and len(r)==len(x[0]) and
                    all(type(v) is int and 0<=v<=9 for v in r) for r in x),'grid cells')
        return [list(r) for r in x]
    require(kind=='concept','kind')
    if output_value:
        require(valid(x),'concept result')
        return x
    check(x)
    return dict(sorted(x.items()))


def points(kind, seed, n):
    rng=Random(seed)
    if kind=='numeric':
        items=[[x] for x in range(-96,97)]
        rng.shuffle(items)
        return items[:n]
    # Shape and color diversity, generated independently of model outputs.
    result=[]; seen=set()
    while len(result)<n:
        h,w=rng.choice(((2,3),(3,2),(3,3),(2,2)))
        x=[[rng.randrange(4) for _ in range(w)] for _ in range(h)]
        key=canonical(x)
        if key not in seen:
            seen.add(key);result.append(x)
    return result


def composition(kind, outer, inner, x):
    y=evaluate(kind,inner,x)
    require(y is not None,'undefined model composition')
    return evaluate(kind,outer,[y] if kind=='numeric' else y)


@lru_cache(maxsize=128)
def internal_document(kind,outer,inner,seed):
    inputs=points(kind,seed,40)
    rows=[[x,normalize(kind,composition(kind,outer,inner,x),True)] for x in inputs]
    return {'kind':kind,'known':rows[:5],'pool':rows[5:25],
            'audit':rows[25:32],'holdout':rows[32:]}


def property_points(kind,arity,seed,n):
    if kind=='numeric' and arity>1:
        rng=Random(seed)
        values=set()
        while len(values)<n:
            values.add(tuple(rng.randrange(-15,16) for _ in range(arity)))
        result=[list(x) for x in sorted(values)]
        rng.shuffle(result)
        return result
    return points(kind,seed,n)


def sign(v):
    return 'negative' if v<0 else 'positive' if v>0 else 'zero'


def property_sample(kind,program,prop,x):
    """A concept experiment about an audited MODEL's behavior, not the external world."""
    y=evaluate(kind,program,x)
    if y is None:
        return None
    if kind=='numeric':
        fields={'sample':'n'+fingerprint(x)[:16],
                'sign':sign(x[0]),'parity':'odd' if x[0]%2 else 'even',
                'magnitude':'small' if abs(x[0])<4 else 'large'}
        if len(x)>1:
            fields['second-sign']=sign(x[1])
            fields['order']='less' if x[0]<x[1] else 'greater' if x[0]>x[1] else 'equal'
        labels={'output-sign':sign(y),'output-parity':'odd' if y%2 else 'even',
                'relative-output':'less' if y<x[0] else 'greater' if y>x[0] else 'equal'}
    else:
        a=tuple(map(tuple,x));b=tuple(map(tuple,y))
        pa=len({v for r in a for v in r});pb=len({v for r in b for v in r})
        na=sum(v!=0 for r in a for v in r);nb=sum(v!=0 for r in b for v in r)
        fields={'sample':'g'+fingerprint(a)[:16],'shape':str(len(a))+'x'+str(len(a[0])),
                'palette':str(pa),'occupancy':str(na),
                'horizontal-symmetry':'yes' if all(r==r[::-1] for r in a) else 'no',
                'vertical-symmetry':'yes' if a==a[::-1] else 'no'}
        # shape token must start with a letter under native categorical schema.
        fields['shape']='s'+fields['shape']
        labels={'shape-changed':'same' if (len(a),len(a[0]))==(len(b),len(b[0])) else 'changed',
                'palette-change':'less' if pb<pa else 'greater' if pb>pa else 'equal',
                'occupancy-change':'less' if nb<na else 'greater' if nb>na else 'equal',
                'value-changed':'same' if a==b else 'changed'}
    require(prop in labels,'property vocabulary')
    return [fields,labels[prop]]


PROPERTIES={'numeric':('output-sign','output-parity','relative-output'),
            'grid':('shape-changed','palette-change','occupancy-change','value-changed')}


@lru_cache(maxsize=128)
def property_document(kind,arity,program,prop,seed):
    rows=[r for x in property_points(kind,arity,seed,64)
          if (r:=property_sample(kind,program,prop,x)) is not None]
    require(len(rows)>=40,'insufficient model-relative examples')
    return {'kind':'concept','known':rows[:6],'pool':rows[6:26],
            'audit':rows[26:33],'holdout':rows[33:41]}


def clean_source(raw):
    require(type(raw) is dict and set(raw)=={'kind',*PARTS},'source fields')
    kind=raw['kind'];require(kind in KINDS,'kind')
    result={'kind':kind};seen=set();schema=None;colors=set()
    for part in PARTS:
        rows=raw[part]
        require(type(rows) is list and (4 if part in ('known','audit','holdout') else 1)<=len(rows)<=64,'partition size')
        result[part]=[]
        for row in rows:
            require(type(row) is list and len(row)==2,'observation format')
            x=normalize(kind,row[0]);y=normalize(kind,row[1],True)
            key=canonical(x)
            require(key not in seen,'duplicate or overlapping input')
            seen.add(key)
            if kind=='numeric':
                schema=schema or [len(x)];require(schema==[len(x)],'mixed arity')
            elif kind=='concept':
                schema=schema or sorted(x);require(schema==sorted(x),'mixed fields')
            elif part in ('known','pool'):
                # Do not derive palette from unrevealed labels or audit/holdout.
                colors.update(v for r in x for v in r)
                if part=='known':
                    colors.update(v for r in y for v in r)
            result[part].append([x,y])
    require(len(seen)<=MAX_ROWS,'source row limit')
    result['schema']=sorted(colors) if kind=='grid' else schema
    return result


class World:
    def __init__(self,document):
        require(type(document) is dict and set(document)=={'sources'},'corpus schema')
        sources=document['sources']
        require(type(sources) is dict and 1<=len(sources)<=MAX_EXTERNAL,'source count')
        self.identity=fingerprint(document)
        self._sources={}
        self.identities={}
        for name,raw in sorted(sources.items()):
            require(type(name) is str and 1<=len(name)<=48 and not name.startswith('self-') and
                    name.isascii() and all(c.isalnum() or c in '-_' for c in name),'source name')
            self._sources[name]=clean_source(raw)
            self.identities[name]=fingerprint(raw)

    def public(self, name, origin=None):
        spec=self._resolve(name,origin)
        # JSON round-trip-free explicit copies: callers never receive host partitions.
        from copy import deepcopy
        return {'kind':spec['kind'],'schema':deepcopy(spec['schema']),
                'rows':deepcopy(spec['known']),'allowed':[deepcopy(x) for x,_ in spec['pool']],
                'origin':deepcopy(origin),'queries':0,'closed':False,'discovery':None,
                'depth':origin['depth'] if origin else 0}

    def initial(self):
        return {name:self.public(name) for name in self._sources}

    def _resolve(self,name,origin):
        if origin is None:
            require(name in self._sources,'unknown source')
            return self._sources[name]
        require(name=='self-'+fingerprint(origin)[:24] and origin['kind'] in KINDS
                and 1<=origin['depth']<=3,'internal scope')
        if origin.get('type')=='property':
            require(origin['kind']=='concept' and origin['parent_kind'] in PROPERTIES,'property scope')
            return clean_source(property_document(origin['parent_kind'],origin['arity'],
                                                 freeze(origin['program']),origin['property'],origin['seed']))
        require(origin.get('type')=='composition' and origin['kind'] in ('numeric','grid'),'composition scope')
        return clean_source(internal_document(origin['kind'],freeze(origin['outer']),
                                              freeze(origin['inner']),origin['seed']))

    def observe(self,name,origin,x):
        spec=self._resolve(name,origin)
        key=canonical(x)
        matches=[y for q,y in spec['pool'] if canonical(q)==key]
        require(len(matches)==1,'unapproved query')
        from copy import deepcopy
        return deepcopy(matches[0])

    def _evidence(self,name,record):
        spec=self._resolve(name,record['origin'])
        allowed={canonical(x):canonical(y) for x,y in spec['known']+spec['pool']}
        rows=record['rows'];seen={canonical(x) for x,_ in rows}
        require(len(seen)==len(rows) and all(allowed.get(canonical(x))==canonical(y) for x,y in rows)
                and all(canonical(x) in seen for x,_ in spec['known']),'invalid evidence')
        return spec

    def audit(self,name,record,candidate):
        """Freeze one candidate using training only. No tuning or candidate search on audit."""
        spec=self._evidence(name,record)
        if candidate is None:
            return {'accepted':False,'correct':0,'total':len(spec['audit']),'checked':0,'reason':'no_consistent_hypothesis'}
        kind=record['kind']
        require(all(canonical(evaluate(kind,candidate,x))==canonical(y) for x,y in record['rows']),
                'candidate contradicts training')
        correct=sum(canonical(evaluate(kind,candidate,x))==canonical(y) for x,y in spec['audit'])
        contrast=len({canonical(y) for _,y in spec['audit']})>=2
        return {'accepted':correct==len(spec['audit']) and contrast,'correct':correct,
                'total':len(spec['audit']),'checked':len(spec['audit']),'reason':'validated' if correct==len(spec['audit']) and contrast
                else 'failed_or_no_contrast'}

    def score(self,state,*,initial=False):
        """Holdout only for explicit post-run evaluation; source-specific raw counts."""
        result={}
        for name,record in state['sources'].items():
            spec=self._evidence(name,record)
            if initial:
                r=self.public(name,record['origin'])
                if 'capabilities' in record:r['capabilities']=record['capabilities']
            else:
                r=record
            models=fit(r)
            correct=wrong=withheld=0
            for x,y in spec['holdout']:
                prediction=output(r,models,x)['answer']
                if prediction is None:
                    withheld+=1
                elif canonical(prediction)==canonical(y):
                    correct+=1
                else:
                    wrong+=1
            result[name]={'kind':r['kind'],'internal':r['origin'] is not None,'correct':correct,
                          'wrong':wrong,'withheld':withheld,'targets':len(spec['holdout'])}
        return result
