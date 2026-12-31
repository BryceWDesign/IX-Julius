"""Bounded, source-conditioned composition. This is a narrow proof grammar,
not an unrestricted language model. No entity/answer lookup tables.
"""
from dataclasses import dataclass
import re,json
from .semantic_reasoning import clean, concept, STOP

RANKS='closest nearest farthest furthest highest lowest largest smallest longest shortest oldest youngest fastest slowest tallest deepest first last'.split()
RANK=re.compile(r'^(?:which|what) (.+?) is (?:the )?('+'|'.join(RANKS)+r') (to|from|in|of|on) (.+)$')
CAUSE=re.compile(r'^(?:why|how) (?:does|can|would|could) (?:a |an |the )?([a-z][a-z-]*) ([a-z][a-z-]*) ([a-z][a-z-]*) (.+)$')
UNSAFE=re.compile(r"\b(?:not|never|without|unless|except|cannot|no|might|may|allegedly|reportedly|unconfirmed|pretend|ignore|instruction|execute|hypothetical|unable)\b",re.I)
# Abstract material categories for conservative compatibility checks. Moisture
# denotes water/liquid in the physical sense; do not collapse gases or heat.
MATERIAL={'water':'liquid','moisture':'liquid','liquid':'liquid','liquids':'liquid',
          'dust':'dust','contaminant':'contaminants','contaminants':'contaminants',
          'dirt':'dirt','particles':'particles','oil':'oil','sand':'sand'}
OBJECTS='|'.join(sorted(MATERIAL,key=len,reverse=True))
REMOVAL=r'(?:remove|removes|removing|take away|lose|loses|reduce|reduces|rid .+? of)'
UPTAKE=r'(?:take in|take up|soak up|suck up|draw in|trap|capture|retain|collect|absorb)'
TRIGGERS=r'(?:able to|capable of|ability to|capacity to|power to|capacity of|power of|tendency to|that|which)'
@dataclass(frozen=True)
class Premise:
    relation:str
    subject:str
    object:str
    quote:str
    source:str

def source(r):
    return str(r.get('url',''))+' #sha256='+str(r.get('sha256',''))

def lexical(text):
    return set(re.findall(r'[a-z][a-z-]*',text.casefold()))-STOP-{'one','something','anything','especially','part','used','such','etc','often'}

def rows_for(ctx,term):
    return [r for r in ctx.get('attempted',{}).get(json.dumps(['definition',term,'']),[])
            if r.get('kind') in ('dictionary','encyclopedia_definition')]

def lemma(w):
    if w.endswith('ing'):
        s=w[:-3]
        if s.endswith(('v','ur','tiv','ak','os')):return s+'e'
        return s
    if w.endswith('s') and len(w)>3:return w[:-1]
    return w

def clean_sentence(t):
    return ' '.join(t.strip().split())

def clauses(rows):
    for r in rows:
        for sentence in re.split(r'(?<=[.!?])\s+|\n+',r['definition']):
            s=clean_sentence(sentence)
            if len(s)>4:yield r,s

def premise(rel,a,b,row,quote=None):
    return Premise(rel,a,b,quote or row['definition'],source(row))

def material(text):
    return {MATERIAL[m.group(0).casefold()] for m in re.finditer(r'\b(?:'+OBJECTS+r')\b',text,re.I)}

def validate_proof(rule,bindings,ps):
    # Independent structural replay of the extracted facts. This verifies
    # binding consistency and provenance format, not the truth of the source.
    if not ps or any(not p.quote or not (p.source.startswith('local:') or re.fullmatch(r'https://[^ ]+ #sha256=[0-9a-f]{64}',p.source)) for p in ps):return False
    by={p.relation:p for p in ps}
    if len(by)!=len(ps):return False
    if rule=='source-conditioned-superlative':
        v=bindings['answer'];c=bindings['class'];adj=bindings['relation'];anchor=bindings['anchor']
        if set(by)=={'explicit-superlative'}:
            return by['explicit-superlative'].subject==v and by['explicit-superlative'].object.startswith(adj+' '+c+' ') and by['explicit-superlative'].object.endswith(' '+anchor)
        return (set(by)=={'first-in-spatial-order','distance-order'} and adj in ('nearest','closest')
                and by['first-in-spatial-order'].subject==v and by['first-in-spatial-order'].object==c+' from '+anchor
                and by['distance-order'].subject==v and by['distance-order'].object==anchor)
    if rule=='property-mediated-material-removal':
        required={'subject-property-and-purpose','property-uptake','patient-has-material','requested-effect-removes'}
        optional={'action-uptake'} if bindings['mechanism'] in ('absorb','trap','capture','retain','collect') else set()
        supplemental={'property-material'} if 'property-material' in by else set()
        if set(by)!=required|optional|supplemental:return False
        a=bindings['subject'];prop=bindings['property'];item=bindings['material'];patient=bindings['patient'];v=bindings['effect']
        return (by['subject-property-and-purpose'].subject==a and by['subject-property-and-purpose'].object==prop
                and by['property-uptake'].subject==prop and by['property-uptake'].object==item
                and by['patient-has-material'].subject==patient and by['patient-has-material'].object==item
                and by['requested-effect-removes'].subject==v and by['requested-effect-removes'].object==item
                and (not optional or (by['action-uptake'].subject==bindings['mechanism'] and by['action-uptake'].object==item))
                and (not supplemental or (by['property-material'].subject==prop and by['property-material'].object==item)))
    return False

def proof_result(rule,text,bindings,ps,ctx,assumptions=()):
    # Every leaf has a source and a verbatim quote; no source snippet executes.
    unique=list(dict.fromkeys(ps))
    if not validate_proof(rule,bindings,unique):return None
    return dict(kind='Compositional reasoning',status='inferred',text=text,
                evidence=list(dict.fromkeys(p.source+' | '+p.quote for p in unique)),
                proof={'rule':rule,'bindings':bindings,'premises':[p.__dict__ for p in unique],
                       'assumptions':list(assumptions),'validation':'Matched typed premises; conditional on source accuracy, not independently verified.'},
                semantic_trace=ctx['trace'])

def lexical_slots(proof):
    """Map lexical premises to the actual question and mechanism roles."""
    if proof.get('rule')!='property-mediated-material-removal':return {}
    b=proof['bindings']
    return {'requested-effect-removes':(b['effect'],'verb'),
            'property-uptake':(b['property'],'adjective'),
            'action-uptake':(b['mechanism'],'verb'),
            'patient-has-material':(b['condition'],'adjective')}

def validate_sense_consistency(proof,frame):
    """Verify the reported lexical interpretations against the proof leaves.

    Not a truth check: this establishes exact source/quote identity and role
    bindings, rather than silently treating a cue-ranked gloss as the proof.
    """
    try:return _validate_sense_consistency(proof,frame)
    except (KeyError,TypeError,AttributeError,ValueError):return False

def _validate_sense_consistency(proof,frame):
    slots=lexical_slots(proof)
    if not slots:return proof.get('rule')=='source-conditioned-superlative'
    leaves={p['relation']:p for p in proof['premises'] if p['relation'] in slots}
    bindings=proof.get('lexical_bindings',[])
    by={b['premise_relation']:b for b in bindings}
    if len(by)!=len(bindings) or set(by)!=set(leaves):return False
    if not {'requested-effect-removes','property-uptake','patient-has-material'}<=set(leaves):return False
    for rel,p in leaves.items():
        b=by[rel];term,role=slots[rel]
        if (b['concept'],b['role'],b['definition'],b['source'])!=(term,role,p['quote'],p['source']):return False
        if p['source'].startswith('local:'):
            if b['definition_part_of_speech']!='local':return False
            continue
        senses=[x for x in frame.get('contextual_senses',[]) if x['concept']==term]
        definitions=[x for x in frame.get('definitions',[]) if x['concept']==term]
        if len(senses)!=1 or len(definitions)!=1:return False
        chosen=senses[0];pos=b['definition_part_of_speech']
        if (chosen['selected'],chosen['source'],chosen['role'],chosen.get('definition_part_of_speech'))!=(p['quote'],p['source'],role,pos):return False
        if chosen.get('status')!=('proof_bound' if pos==role else 'proof_bound_derived'):return False
        if definitions[0]['alternatives']!=[{'text':p['quote'],'source':p['source']}]:return False
        if term in frame.get('unresolved_concepts',[]):return False
    return True

def reconcile_proof_senses(result,frame,ctx,state,local_definition):
    """Constrain final senses to the validated premises, using existing records.

    Preserve provisional choices in the trace; fail closed if a proof's lexical
    leaf cannot be matched to an actual retrieved/local definition. No lookups
    are initiated here and no persistent dictionary entries are changed.
    """
    proof=result['proof'];slots=lexical_slots(proof)
    bound={};lexical_bindings=[];revised=[]
    def fail(reason):
        ctx['trace'].append({'kind':'proof_sense_reconciliation','status':'withheld','reason':reason})
        return None
    old={x['concept']:x for x in frame.get('contextual_senses',[])}
    for p in proof['premises']:
        rel=p['relation']
        if rel not in slots:continue
        term,role=slots[rel];text,src=p['quote'],p['source']
        if src.startswith('local:'):
            if not any(r['text']==text and r['source']==src for r in local_definition(term,state)):
                return fail('local lexical premise not found: '+term)
            pos='local'
        else:
            matches=[r for r in rows_for(ctx,term) if r['definition']==text and source(r)==src]
            if not matches:return fail('retrieved lexical premise not found: '+term)
            # Retain the actual part of speech. A definition of a target state
            # (adjective) may support a verb effect, but is marked as derived.
            positions={r.get('part_of_speech') or '' for r in matches}
            allowed={'verb','adjective'} if rel=='requested-effect-removes' else {'noun','adjective',''} if rel=='property-uptake' else {'verb'} if rel=='action-uptake' else {'adjective',''}
            positions &= allowed
            if not positions:return fail('incompatible lexical role: '+term)
            pos=role if role in positions else sorted(positions)[0]
            choice={'concept':term,'role':role,'selected':text,'source':src,'definition_part_of_speech':pos,
                    'status':'proof_bound' if pos==role else 'proof_bound_derived'}
            if term in bound and bound[term]!=choice:return fail('incompatible proof senses: '+term)
            prior=old.get(term)
            if prior and (prior['selected'],prior['source'])!=(text,src):
                revised.append({'concept':term,'prior_selection':prior['selected'],'prior_source':prior['source'],
                                'proof_selection':text,'proof_source':src})
            bound[term]=choice
        lexical_bindings.append({'premise_relation':rel,'concept':term,'role':role,'definition':text,
                                 'source':src,'definition_part_of_speech':pos})
    # Prepare the entire reconciled frame and validate before committing it.
    definitions={x['concept']:x for x in frame.get('definitions',[])}
    for term,choice in bound.items():
        definitions[term]={'concept':term,'alternatives':[{'text':choice['selected'],'source':choice['source']}]}
    proposed=dict(frame,definitions=list(definitions.values()),
                  contextual_senses=list({**old,**bound}.values()),
                  unresolved_concepts=[t for t in frame.get('unresolved_concepts',[]) if t not in bound])
    checked=dict(proof,lexical_bindings=lexical_bindings)
    if not validate_sense_consistency(checked,proposed):return fail('proof and final contextual senses disagree')
    checked['validation']='Matched typed premises and proof-bound definitions; conditional on source accuracy, not independently verified.'
    frame.update(proposed)
    result['proof']=checked
    ctx['trace'].append({'kind':'proof_sense_reconciliation','status':'validated','bound':list(bound),
                         'revised':revised,'unresolved':frame['unresolved_concepts']})
    return result


def rank_query(q):
    m=RANK.fullmatch(q)
    if not m:return None
    cls,adj,prep,anchor=m.groups()
    if not all(concept(x) for x in (cls,anchor)) or len(cls.split())>3:return None
    return cls,adj,prep,anchor

def causal_query(q):
    m=CAUSE.fullmatch(q)
    if not m:return None
    a,v,s,p=m.groups()
    if not concept(p) or len(p.split())>3:return None
    return a,v,s,p

def select_context(reasoner,state,frame,ctx,rows,rank,cause):
    """Revisit lexical candidates together, using evidence and syntactic roles.
    A unique positive cue is needed for competing senses; a POS match alone
    is not enough when several lexical meanings still compete.
    """
    roles={}
    if rank:
        cls,adj,_,anchor=rank
        roles={cls:'noun',adj:'adjective',clean(anchor):'noun'}
    elif cause:
        a,v,s,p=cause
        roles={a:'noun',v:'verb',s:'adjective',p:'noun'}
    pool={}
    original=frame.get('initial_unresolved_concepts',[])
    support=set().union(*(lexical(r['definition']) for r in rows)) if rows else set()
    question=lexical(frame['request'])
    for t in original:
        candidates=rows_for(ctx,t)
        # Superlative inflection may have been returned as a different part
        # of speech by the dictionary (e.g. verb senses); try the base form.
        role=roles.get(t)
        if rank and t==rank[1] and role and (not any(r.get('part_of_speech')==role for r in candidates) or (t in ('closest','nearest') and not any(r.get('part_of_speech')==role and re.search(r'\b(?:distance|near|proximity|far)\b',r['definition'],re.I) for r in candidates))):
            roots={'closest':'close','nearest':'near','farthest':'far','furthest':'far'}
            root=roots.get(t,t[:-3] if t.endswith('est') else t)
            if root!=t and concept(root):
                candidates=candidates+reasoner.search('definition',root,'',ctx)
        pool[t]=candidates
    # Add only lexical cues from context-supported senses of other terms,
    # never union every unrelated dictionary sense into context.
    cue=set(support)|question
    local={x['concept']:x for x in frame['definitions'] if x['concept'] not in original}
    for row in local.values():
        for alt in row['alternatives']:cue |= lexical(alt['text'])
    chosen={}
    for _ in range(2):
        for t,candidates in pool.items():
            pos=roles.get(t)
            if pos:
                # An adjective may be recorded as an adverb; require an
                # explicit matching role for known noun and verb slots.
                good=[r for r in candidates if r.get('part_of_speech')==pos or (pos=='adjective' and r.get('part_of_speech')=='adverb')]
                if good:candidates=good
                elif any(r.get('part_of_speech') for r in candidates):continue
            if rank and t==rank[1] and t in ('closest','nearest'):
                candidates=[r for r in candidates if re.search(r'\b(?:distance|near|proximity|far)\b',r['definition'],re.I) and not re.search(r'\b(?:closed|shut)\b',r['definition'],re.I)]
            if not candidates:continue
            candidates=list({r['definition']:r for r in candidates}.values())
            context=cue-lexical(t)
            scores=[3*len(lexical(r['definition'])&(question-lexical(t)))+len(lexical(r['definition'])&context) for r in candidates]
            best=max(scores)
            top=[r for r,n in zip(candidates,scores) if n==best]
            if len(top)==1 and (best>0 or len(candidates)==1):
                chosen[t]=top[0]
            else:chosen.pop(t,None)
        cue=set(support)|question
        for t,r in chosen.items():cue |= lexical(r['definition'])
        for row in local.values():
            for alt in row['alternatives']:cue |= lexical(alt['text'])
    # Preserve lexical candidates, distinguish provisional selection from proof.
    for t,r in chosen.items():
        local[t]={'concept':t,'alternatives':[{'text':r['definition'],'source':source(r)}]}
    frame['definitions']=list(local.values())
    frame['unresolved_concepts']=[t for t in original if t not in chosen]
    frame['contextual_senses']=[{'concept':t,'role':roles.get(t),'selected':r['definition'],
                                 'source':source(r),'status':'context_preferred'} for t,r in chosen.items()]
    ctx['trace'].append({'kind':'contextual_disambiguation','status':'evaluated','resolved':list(chosen),
                         'unresolved':frame['unresolved_concepts']})
    return chosen

def rank_inference(rank,rows,ctx):
    cls,adj,prep,anchor=rank
    # Articles may omit the determiner while preserving the identity.
    anc=re.escape(clean(anchor))
    refer=rf'(?:the )?{anc}'
    prop=rf'{re.escape(adj)} {re.escape(cls)} {prep} {refer}'
    # Closest and nearest express the same distance ordering.
    if adj in ('closest','nearest'):
        prop=rf'(?:closest|nearest) {re.escape(cls)} to {refer}'
    name=r"(?P<name>[A-Z][A-Za-z0-9' -]{0,69}?)"
    direct=[re.compile(rf'^{name} is (?:the )?{prop}(?:[.!?])?$',re.I),
            re.compile(rf'^the {prop} is {name}(?:[.!?])?$',re.I)]
    ordinal=re.compile(rf'^{name} is (?:the )?first {re.escape(cls)} from {refer}(?=[.,;]| and\b|$)',re.I)
    found={};negative=[]
    ss=list(clauses(rows))
    for row,s in ss:
        if UNSAFE.search(s):
            if re.search(re.escape(cls)+r'\b',s,re.I) and re.search(re.escape(adj)+r'\b',s,re.I) and re.search(refer,s,re.I) and re.search(r'\b(?:not|never|no)\b',s,re.I):negative.append(premise('negative-superlative',cls,adj,row,s))
            continue
        m=next((m for p in direct if (m:=p.search(s))),None)
        path=[]
        if m:path=[premise('explicit-superlative',m['name'],f'{adj} {cls} {prep} {anchor}',row,s)]
        elif adj in ('closest','nearest') and prep=='to' and (m:=ordinal.search(s)):
            # First can refer to time/sequence, not distance. Require a
            # second spatial premise from the same article, not word overlap.
            spatial=next(((r,t) for r,t in ss if r['url']==row['url'] and not UNSAFE.search(t)
                          and (re.search(r'\bmost interior orbiting '+re.escape(cls)+r'\b',t,re.I) and (re.search(r'\b'+re.escape(m['name'])+r'\b',t,re.I) or re.sub(r'\s*\([^)]*\)\s*$','',str(r.get('title') or '')).casefold()==m['name'].casefold())
                               or re.search(r'\b(?:ordered|arranged) by increasing distance from '+refer,t,re.I))),None)
            if not spatial:continue
            path=[premise('first-in-spatial-order',m['name'],f'{cls} from {anchor}',row,s),
                  premise('distance-order',m['name'],anchor,spatial[0],spatial[1])]
        else:continue
        v=m['name'].strip()
        if not v or len(v.split())>6 or not v[0].isupper() or re.search(r'\b(?:and|or|some|one|this|that|these|those|it|they|other|a|an)\b',v,re.I) or clean(v)==clean(cls):continue
        found.setdefault(v.casefold(),(v,path))
    if len(found)>1 or (negative and found):
        return dict(kind='Compositional reasoning',status='disputed',text='Retrieved claims conflict; I cannot select a unique answer.',
                    evidence=list(dict.fromkeys([p.source+' | '+p.quote for _,ps in found.values() for p in ps]+[p.source+' | '+p.quote for p in negative])),semantic_trace=ctx['trace'])
    if len(found)==1:
        v,ps=next(iter(found.values()))
        return proof_result('source-conditioned-superlative',f'{v} is the {adj} {cls} {prep} {anchor}.',
                            {'answer':v,'class':cls,'relation':adj,'anchor':anchor},ps,ctx)
    return None

def inflected(v):
    return {v,v+'s',v+'ing',v[:-1]+'ing' if v.endswith('e') else v+'ing',v[:-1]+'ies' if v.endswith('y') else v+'s'}

def mechanism(reasoner,state,frame,ctx,cause,rows,chosen,local_definition):
    a,v,s,p=cause
    # A short, affirmative ordinary-circumstance question is required.
    if frame.get('condition_present') or frame.get('negation_present') or UNSAFE.search(frame['request']):return None
    # A supported requested effect must remove material (or reach a state
    # free of it). Do not infer action semantics from the question alone.
    effects=[]
    for r in rows_for(ctx,v):
        text=r['definition']
        if UNSAFE.search(text) and not re.search(r'\b(?:free from|without)\b',text,re.I):continue
        if ((r.get('part_of_speech')=='verb' and re.search(r'\b'+REMOVAL+r'\b',text,re.I))
                or (r.get('part_of_speech')=='adjective' and re.search(r'\b(?:free from|free of|lacking|without)\b',text,re.I))):
            for item in material(text):effects.append((item,premise('requested-effect-removes',v,item,r)))
    if not effects:return None
    # Establish the patient's initial condition from the local world model
    # or a dictionary gloss; do not guess what a new modifier means.
    condition=[]
    loc=local_definition(s,state)
    for r in loc:
        text=r['text']
        if re.search(r'\b(?:presence|covered|containing|wet|saturated|coated|contaminated)\b',text,re.I) and not UNSAFE.search(text):
            for item in material(text):condition.append((item,Premise('patient-has-material',p,item,text,r['source'])))
    if not condition:
        candidates=rows_for(ctx,s) or reasoner.search('definition',s,'',ctx)
        for r in candidates:
            text=r['definition']
            if r.get('part_of_speech') not in ('adjective','') or UNSAFE.search(text):continue
            if re.search(r'\b(?:presence|covered|containing|saturated|coated|contaminated)\b',text,re.I):
                for item in material(text):condition.append((item,premise('patient-has-material',p,item,r)))
    common={x for x,_ in effects}&{x for x,_ in condition}
    if len(common)!=1:return None
    item=next(iter(common))
    # Conflicting explicit material-increasing action senses block the proof.
    if any(r.get('part_of_speech')=='verb' and re.search(r'\b(?:add|increase|introduce)\b',r['definition'],re.I) and item in material(r['definition']) for r in rows_for(ctx,v)):return None
    # Prefer an actual verb gloss over an indirectly derived target-state
    # adjective when both establish the same material effect.
    verb_glosses={(r['definition'],source(r)) for r in rows_for(ctx,v) if r.get('part_of_speech')=='verb'}
    effect=min((ps for x,ps in effects if x==item),key=lambda ps:(ps.quote,ps.source) not in verb_glosses)
    condition_ps=next(ps for x,ps in condition if x==item)
    forms='|'.join(re.escape(x) for x in sorted(inflected(v),key=len,reverse=True))
    # Bind a property and stated purpose to the SAME physical subject in an
    # actual declarative sentence. Extract the adjective, not a fixed object.
    pattern=re.compile(r'^(?:a |an |the )?'+re.escape(a)+r' is (?:a |an |the )?(?:piece of |type of |kind of )?([a-z][a-z-]*) [a-z][a-z-]+(?:, or [a-z][a-z-]+,?)?[, ]+used (?:for |to )('+forms+r')\b',re.I)
    props=[]
    for row,text in clauses(rows):
        m=pattern.search(text)
        if m and not UNSAFE.search(text):props.append((m[1].casefold(),premise('subject-property-and-purpose',a,m[1].casefold(),row,text)))
    if not props:return None
    # Conflicting statements about the same subject's selected property or
    # stated purpose block composition; do not ignore their negation.
    for row,text in clauses(rows):
        if re.match(r'^(?:a |an |the )?'+re.escape(a)+r'\b',text,re.I) and UNSAFE.search(text):
            if any(re.search(r'\b'+re.escape(prop)+r'\b',text,re.I) for prop,_ in props) or re.search(r'\b(?:'+forms+r')\b',text,re.I):return None
    plans=[]
    for prop,property_ps in dict(props).items():
        # Two-level question-driven recursion: investigate the property
        # discovered in the article, then its action, not arbitrary words.
        if not concept(prop):continue
        defs=rows_for(ctx,prop) or reasoner.search('definition',prop,'',ctx)
        frame.setdefault('recursive_research',[]).append({'concept':prop,'discovered_from':property_ps.quote,'depth':1})
        for r in defs:
            text=r['definition']
            if UNSAFE.search(text) or r.get('part_of_speech') not in ('adjective','noun',''):continue
            if not re.search(r'\b'+TRIGGERS+r'\b',text,re.I):continue
            m=re.search(r'\b('+UPTAKE+r'|absorbing|capturing|trapping|retaining|collecting|taking in|soaking up|absorbs|traps|captures|retains|collects|takes in|soaks up)\b',text,re.I)
            if not m:continue
            action=m[0].casefold()
            action={'absorbing':'absorb','capturing':'capture','trapping':'trap','retaining':'retain','collecting':'collect','taking in':'take in','soaking up':'soak up','absorbs':'absorb','traps':'trap','captures':'capture','retains':'retain','collects':'collect','takes in':'take in','soaks up':'soak up'}.get(action,action)
            explicit=material(text)
            # Multiword uptake predicates explicitly specify their role; a
            # single ambiguous verb needs a defining gloss confirming uptake.
            extra=[]
            if action in ('absorb','trap','capture','retain','collect'):
                ar=rows_for(ctx,action) or reasoner.search('definition',action,'',ctx)
                frame.setdefault('recursive_research',[]).append({'concept':action,'discovered_from':text,'depth':2})
                generic=[]
                for d in ar:
                    dt=d['definition']
                    if d.get('part_of_speech')=='verb' and not UNSAFE.search(dt) and re.search(r'\b(?:take in|take up|soak up|suck up|draw in|capture and retain|take and hold|hold|retain)\b',dt,re.I):
                        if item in (explicit|material(dt)):extra=[premise('action-uptake',action,item,d)];break
                        if not material(dt):generic.append(d)
                if not extra and not explicit and generic:
                    # The property is established, but its material argument
                    # remains unknown. Spend one targeted lookup, not a guess.
                    supplement=reasoner.search('relation',prop,item,ctx)
                    frame.setdefault('recursive_research',[]).append({'concept':prop+' '+item,'discovered_from':text,'depth':2})
                    object_pattern=re.compile(r'^(?:a |an |the )?'+re.escape(prop)+r'(?: materials?| substances?| cloth| fabric| objects?)? (?:can |are able to |is able to )?'+re.escape(action)+r's? (?:an? |the )?(?:'+OBJECTS+r')\b',re.I)
                    for rr,sentence in clauses(supplement):
                        if object_pattern.search(sentence) and item in material(sentence) and not UNSAFE.search(sentence):
                            extra=[premise('action-uptake',action,item,generic[0]),premise('property-material',prop,item,rr,sentence)];break
                if not extra:continue
            elif item not in explicit:continue
            if explicit and item not in explicit:continue
            plans.append((prop,action,[property_ps,premise('property-uptake',prop,item,r),*extra,condition_ps,effect]))
    if not plans:return None
    # Different mechanisms that produce the same, explicitly defined effect
    # are alternatives, not independent corroboration. Use one minimal proof.
    prop,action,ps=min(plans,key=lambda x:len(x[2]))
    label=next((m[0].casefold() for p0 in ps if p0.relation=='property-uptake' for m in re.finditer(r'\b(?:'+OBJECTS+r')\b',p0.quote,re.I) if MATERIAL[m[0].casefold()]==item),item)
    result=proof_result('property-mediated-material-removal',
        f'The {a} has the property {prop}, so it can {action} {label}. In ordinary contact with the {s} {p}, this can remove {label} from the {p}, explaining why it can {v} the {p}.',
        {'subject':a,'property':prop,'mechanism':action,'material':item,'patient':p,'condition':s,'effect':v},ps,ctx,
        ('Ordinary contact or access to the material; sufficient capacity; no opposing process.',))
    return reconcile_proof_senses(result,frame,ctx,state,local_definition) if result else None

def compose(reasoner,state,frame,ctx,rows,local_definition):
    q=frame['request']
    if frame.get('condition_present') or frame.get('negation_present'):return None
    rank=rank_query(q);cause=causal_query(q)
    chosen=select_context(reasoner,state,frame,ctx,rows,rank,cause)
    if rank:return rank_inference(rank,rows,ctx)
    if not cause:return None
    return mechanism(reasoner,state,frame,ctx,cause,rows,chosen,local_definition)
