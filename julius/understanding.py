"""Generalization over typed data: induce, discriminate, transfer, abstain."""
import re
from .core import require,canonical,fingerprint
from . import understanding_numeric as numeric,understanding_grid as spatial,understanding_relational as relational

ENGINES={'numeric':numeric,'grid':spatial,'relational':relational}
DEFAULTS={'numeric':30000,'grid':3500,'relational':14000}
MAX_PROGRAMS=64
ENGINE_VERSION='typed-composition-v1'
def name(s):
    require(type(s) is str and 1<=len(s)<=50 and re.fullmatch(r'[a-zA-Z0-9_ -]+',s) is not None,'relation/entity token')
    return s
def normalize(domain,x,answer=False):
    if domain=='numeric':
        if answer:require(type(x) is int and abs(x)<=10**9,'numeric output');return x
        require(type(x) is list and 1<=len(x)<=4 and all(type(a) is int and abs(a)<=10000 for a in x),'numeric input')
        return x
    if domain=='grid':
        require(type(x) is list and 1<=len(x)<=30 and type(x[0]) is list and 1<=len(x[0])<=30 and
                all(type(r) is list and len(r)==len(x[0]) and all(type(v) is int and 0<=v<=9 for v in r) for r in x),'grid dimensions/cells')
        return x
    require(domain=='relational','understanding domain')
    if answer:require(type(x) is bool,'relational label');return x
    require(type(x) is dict and set(x)=={'facts','query'} and type(x['facts']) is list and len(x['facts'])<=128 and
            type(x['query']) is list and len(x['query'])==2,'finite relation input fields')
    facts=[]
    for f in x['facts']:
        require(type(f) is list and len(f)==3,'relation triple')
        facts.append(tuple(name(a) for a in f))
    require(len({r for r,a,b in facts})<=12,'predicate vocabulary bound')
    return {'facts':[list(f) for f in sorted(set(facts))],'query':[name(a) for a in x['query']]}
def clean_request(domain,train,targets,budget=None):
    require(type(domain) is str and domain in ENGINES,'understanding domain')
    require(type(train) is list and 1<=len(train)<=64 and type(targets) is list and 1<=len(targets)<=64,'understanding request size')
    rows=[]
    for row in train:
        require(type(row) is list and len(row)==2,'training pair')
        rows.append([normalize(domain,row[0]),normalize(domain,row[1],True)])
    targets=[normalize(domain,x) for x in targets]
    seen=[canonical(x) for x,y in rows]+[canonical(x) for x in targets]
    require(len(set(seen))==len(seen),'duplicate or overlapping inputs')
    if domain=='numeric':require(all(len(x)==len(rows[0][0]) for x in [r[0] for r in rows]+targets),'mixed numeric arity')
    if domain=='relational':require(len({r for x,y in rows for r,a,b in x['facts']})<=12,'training predicate vocabulary')
    b=DEFAULTS[domain] if budget is None else budget
    require(type(b) is int and 100<=b<=60000,'search budget')
    require(len(canonical([rows,targets]))<=800000,'understanding request byte bound')
    return rows,targets,b

def value(domain,p,x):
    try:
        y=ENGINES[domain].evaluate(p,x)
        if y is None:return None
        if domain=='grid':y=[list(r) for r in y]
        return normalize(domain,y,True)
    except (ValueError,TypeError,IndexError,KeyError,OverflowError,RecursionError):return None

def predict(domain,programs,targets):
    out=[];ambiguity=[]
    for i,x in enumerate(targets):
        vals=[value(domain,p,x) for p in programs]
        distinct={canonical(v) for v in vals if v is not None}
        # None is not a vote: an undefined competing hypothesis forces abstention.
        if vals and len(distinct)==1 and all(v is not None for v in vals):out.append(vals[0])
        else:out.append(None)
        ambiguity.append(dict(target=i,distinct_defined=len(distinct),undefined=sum(v is None for v in vals)))
    return out,ambiguity

def solve(domain,train,targets,library=(),budget=None):
    rows,targets,budget=clean_request(domain,train,targets,budget)
    from .expansion_programs import validate_library
    library=validate_library(library)
    programs,diagnostics=ENGINES[domain].search(rows,targets,library,budget)
    # Independently re-evaluate every proposed hypothesis on all observations.
    # Search caches and heuristics are never authoritative.
    rejected=0;checked=[]
    for p in {canonical(p):p for p in programs}.values():
        if all(value(domain,p,x)==y for x,y in rows):checked.append(p)
        else:rejected+=1
    programs=checked;answers,ambiguity=predict(domain,programs,targets)
    model=dict(engine=ENGINE_VERSION,domain=domain,arity=len(rows[0][0]) if domain=='numeric' else None,
               demonstrations=fingerprint(rows),library_anchor=fingerprint(library),programs=programs if len(programs)<=MAX_PROGRAMS else [],
               transferable=bool(programs) and len(programs)<=MAX_PROGRAMS)
    # The search is finite and semantically deduplicated; transfer is a model
    # prediction subject to verification, not proof of unique identifiability.
    return dict(status='answered' if all(v is not None for v in answers) else 'partial' if any(v is not None for v in answers) else 'withheld',
                domain=domain,predictions=[dict(input=x,answer=y) for x,y in zip(targets,answers,strict=True)],
                hypothesis_count=len(programs),rejected_on_recheck=rejected,model=model,
                disagreement=ambiguity,query_candidates=[i for i,x in enumerate(ambiguity) if x['distinct_defined']>1],
                search=diagnostics,scope='bounded evidence-consistent inductive hypotheses; unknown rules can exist outside the search')

def reuse(model,targets):
    require(type(model) is dict and model.get('engine')==ENGINE_VERSION and model.get('domain') in ENGINES,'invalid or incompatible model')
    domain=model['domain'];require(type(targets) is list and 1<=len(targets)<=64,'transfer target size')
    targets=[normalize(domain,x) for x in targets]
    if domain=='numeric':require(all(len(x)==model['arity'] for x in targets),'transfer arity')
    require(type(model.get('programs')) is list and len(model['programs'])<=MAX_PROGRAMS and len(canonical(model))<=1000000,'model size')
    programs=model['programs'] if model.get('transferable') else []
    answers,ambiguity=predict(domain,programs,targets)
    return dict(status='answered' if all(v is not None for v in answers) else 'partial' if any(v is not None for v in answers) else 'withheld',
                domain=domain,predictions=[dict(input=x,answer=y) for x,y in zip(targets,answers,strict=True)],
                disagreement=ambiguity,model_anchor=fingerprint(model),hypothesis_count=len(programs),
                scope='reused data-only hypotheses from prior demonstration evidence; no new training labels')
