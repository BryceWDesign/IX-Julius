"""Shared semantic entry point: analyze intent and concepts BEFORE engine selection.

A bounded compositional world model plus native tools. No question/answer lookup,
no eval or external AI. All public evidence remains untrusted. Rules are reusable
qualitative relations with explicit guards, not test-specific answer strings.
"""
from collections import defaultdict
from copy import copy,deepcopy
from functools import lru_cache
from pathlib import Path
import json,re
from .language import catalog
from .semantic_reasoning import Reasoner, seeds, clean, norm, concept, STOP
ROOT=Path(__file__).resolve().parents[1]
WORLD=ROOT/'lexicon'/'world_concepts.json'
WORDS=re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")
CONTROL=re.compile(r'^(?:understand:|knowledge:|research:|mission:|plan:|interpret:|teach meaning:|context:|speaker:|choose\b|correct\b|forget\b|remember\b|teach\b|copy vocabulary\b|clear\b|show\b|undo\b|vocabulary\b|learn from context\b|predict\b|investigate\b|repair\b|run\b|unified status\b|english help\b|concept help\b|help\b|why[?. ]*$|explain[?. ]*$|cancel\b|stop\b|yes[?. ]*$|no[?. ]*$)',re.I)
QWORD=re.compile(r'\b(?:what|why|how|which|who|where|when|whether|does|do|did|is|are|will|would|can|could|should|must|has|have)\b')
QUESTION_START=re.compile(r'^(?:what|why|how|which|who|where|when|does|do|did|is|are|will|would|can|could|should|must|has|have|define|look up|explain|describe|compare|compute|calculate|solve|tell me|find out|work out|determine|give me)\b')
DEFINITION=re.compile(r'^(?:define |look up |meaning of |what (?:does|do) .+ mean\b|what (?:is|are) (?:a|an) )')
SUBJECT_BREAK=set("a an the some any one another this that these those it they he she i you we my your our and or but than then instead versus vs of in into on onto upon over under from to at near with without against through inside outside whether if when which who what where why how is are was were be been being am has have had does do did will would can could should must may might gain gains lose loses losing gaining heat initially first next eventually both either each same identical sits sit put place placed places dropped drop falls fall fell touch touches touching contacts contact immersed immerses submerged submerge read compare give tell find explain stops stop stopped work works working glow glowing light lighted break breaks broke broken".split())
# Explicit action and condition words matter even if dictionary senses are absent.
OP_WORDS=set("gain lose increases decreases heavier lighter weighs weight mass full empty sealed waterproof intact hot cold warm cool soft hard break impact fall dropped remove removed stops stopped unplugged unplug loss lost run out necessary necessarily likely causes because before after inside outside".split())

@lru_cache(maxsize=1)
def world():
    entries=json.loads(WORLD.read_text(encoding='utf8'))
    alias={}
    for k,v in entries.items():
        for a in [k]+v.get('aliases',[]):alias[a]=k
    return entries,alias

def tokens(s):return WORDS.findall(s.casefold().replace('’',"'"))
def phrase(s):return ' '.join(tokens(s))
def has(pattern,text):return bool(re.search(pattern,text,re.I))
def ontology_name(s):return world()[1].get(phrase(s),norm(s))
def local_definition(term,state):
    w,alias=world();key=alias.get(term,term)
    vals=[]
    if key in w:vals.append({'text':w[key]['definition'],'source':'local:world-concepts:'+key})
    data,aliases=seeds();k=aliases.get(term,term)
    if k in data:vals.append({'text':data[k]['definition'],'source':'local:semantic-definitions:'+k})
    senses=catalog(state.get('lessons',[])).get(term,())
    vals += [{'text':s.gloss,'source':'local:'+s.source+':'+term,'cues':sorted(s.cues)} for s in senses[:6]]
    return vals[:8]

def scan(text,state):
    raw=tokens(text);w,aliases=world();sa=seeds()[1];protected=catalog(state.get('lessons',[]))
    vocab={**{k:k for k in protected},**sa,**aliases};out=[];i=0
    # Prefer the longest known concept phrase without erasing original wording.
    while i<len(raw):
        item=None
        for n in range(min(5,len(raw)-i),0,-1):
            span=' '.join(raw[i:i+n])
            if span in vocab and (n>1 or span not in STOP or span in OP_WORDS):
                item={'surface':span,'concept':vocab[span],'start':i,'end':i+n};break
        if item:
            out.append(item);i=item['end'];continue
        word=raw[i]
        if word not in STOP and word not in SUBJECT_BREAK and len(word)>1 and not word.isdigit():
            out.append({'surface':word,'concept':word,'start':i,'end':i+1})
        i+=1
    return raw,out[:48]

def target_clause(text):
    # Keep all earlier text as premises; select the last interrogative/request
    # clause, including questions at the end of a conditional or short narrative.
    s=text.casefold().replace('’',"'").strip()
    parts=re.split(r'(?<=[.!?;])\s+|,\s+(?=(?:what|why|how|which|who|where|when|does|do|is|are|will|would|can|could|should|must)\b)',s)
    for p in reversed(parts):
        p=p.strip(' .!?')
        if QUESTION_START.match(p):return p
    m=re.search(r'\b(?:tell me|could you explain|can you explain|i want to know)\s+(.*)',s)
    if m:return m[1].strip(' .!?')
    return s.rstrip(' .!?')

def analyze(raw,state):
    t=raw.strip();q=target_clause(t);ts,mentions=scan(t,state)
    is_control=bool(CONTROL.match(t))
    explicit=t.casefold().startswith(('semantic:','web research:','web read:'))
    is_question=explicit or (not is_control and (bool(QUESTION_START.match(q)) or ('?' in t)))
    kind='control' if is_control and not explicit else 'question' if is_question else 'statement'
    if explicit:kind='question'
    intents=[]
    if kind=='question':
        if DEFINITION.match(q) or has(r'\b(?:meaning|definition) of\b',q):intents.append('definition')
        patterns={
          'cause':r'\b(?:why|because|explain|cause|reason|help|stops?|stopped)\b',
          'comparison':r'\b(?:which|more|less|heavier|lighter|larger|smaller|better|safer|versus|compared)\b',
          'direction':r'\b(?:gain|lose|flow|transfer|direction|increase|decrease)\b',
          'possibility':r'\b(?:necessarily|possible|could|can|will|would|must|does|do|is)\b',
          'quantity':r'\b(?:how many|how much|calculate|compute|measure|amount|number)\b',
          'location':r'\b(?:where|location)\b',
          'identity':r'\b(?:what|who|which)\b',
          'sequence':r'\b(?:when|before|after|first|last)\b'
        }
        for intent,p in patterns.items():
            if has(p,q):intents.append(intent)
        if not intents:intents=['information']
    defs=[];missing=[];seen=set()
    for m in mentions:
        k=m['concept']
        if k in seen:continue
        seen.add(k);d=local_definition(k,state)
        if d:defs.append({'concept':k,'alternatives':d[:4]})
        elif len(missing)<16:missing.append(k)
    # Keep analysis compact in stored chats. Full local definition alternatives
    # and unknown terms are retained for every substantive question.
    return {'intent':kind,'request':q[:240],'operations':intents,'concepts':list(dict.fromkeys(m['concept'] for m in mentions))[:32],
            'definitions':defs[:18],'unresolved_concepts':missing,
            'condition_present':has(r'\b(?:if|when|assuming|unless|without)\b',t),
            'negation_present':has(r"\b(?:not|never|without|cannot|no|don't|doesn't|didn't)\b",t),
            'pipeline':'universal-semantic-first-v1'}

def answer(rule,text,evidence,bindings,assumptions=()):
    return dict(kind='Semantic reasoning',status='supported',text=text,evidence=list(evidence),
                proof={'rule':rule,'bindings':bindings,'assumptions':list(assumptions)},semantic_trace=[])

def evidence(*terms):
    w=world()[0]
    return ['local:world-concepts:'+t+' | '+w[t]['definition'] for t in dict.fromkeys(terms) if t in w]

def temp_objects(text):
    ts=tokens(text);w,alias=world();items=[]
    for i,t in enumerate(ts[:-1]):
        k=alias.get(t,t);d=w.get(k,{})
        if d.get('dimension')!='temperature' or 'rank' not in d:continue
        # Bind a modifier to the following nominal phrase, not another adjective,
        # operator, preposition, or question phrase. Entity name is from input.
        words=[]
        for s in ts[i+1:i+5]:
            if s in SUBJECT_BREAK or s in ('hot','warm','cool','cold','heated','chilled') or s.isdigit():break
            words.append(s)
        if words:items.append({'term':k,'rank':d['rank'],'entity':' '.join(words),'head':words[-1],'start':i,'end':i+1+len(words)})
    # Deduplicate mentions; conflicting temperatures cannot be assumed identical.
    return items

def thermal(text,frame):
    q=frame['request'];t=text.casefold()
    if not has(r'\b(?:heat|thermal energy|temperature|warmer|cooler|warm up|cool down|what happens)\b',q):return None
    if not has(r'\b(?:gain|gains|lose|loses|flow|transfer|warm|cool|warmer|cooler|increase|decrease|direction|which|what happens)\b',q):return None
    if has(r"\b(?:not touching|not in contact|no contact|without contact|not placed|not immersed|insulated|thermally isolated|vacuum|refrigeration|heat pump|same temperature|nearby|near |beside|not touching)\b",t):return None
    items=temp_objects(t)
    if len({(o['head'],o['rank']) for o in items})!=2:return None
    a,b=items[:2]
    if a['rank']==b['rank'] or a['head']==b['head']:return None
    between=' '.join(tokens(t)[a['end']:b['start']])
    if not has(r'\b(?:in|into|on|onto|against|touch|touches|touching|contact|with|immersed|submerged|against)\b',between):return None
    low,high=sorted([a,b],key=lambda o:o['rank'])
    # Identify the requested body using the actual noun, retaining two alternatives.
    named=[o for o in (a,b) if re.search(r'\b'+re.escape(o['head'])+r's?\b',q)]
    if len(named)==1:
        o=named[0];verb='gains' if o is low else 'loses'
        text='The '+o['entity']+' initially '+verb+' heat. Heat flows from the higher-temperature '+high['entity']+' to the lower-temperature '+low['entity']+' during ordinary passive contact.'
    elif has(r'\b(?:which|where|direction|from|what happens)\b',q):
        if has(r'\b(?:lose|loses|cool down|cools)\b',q):text='The '+high['entity']+' loses heat to the '+low['entity']+'.'
        else:text='The '+low['entity']+' gains heat from the '+high['entity']+'.'
    else:return None
    return answer('passive-temperature-gradient',text,evidence(low['term'],high['term'],'heat','heat transfer'),
                  {'higher_temperature':high['entity'],'lower_temperature':low['entity'],'contact':between},['ordinary passive contact; no active work or additional stronger heat source'])

def impact(text,frame):
    t=text.casefold();q=frame['request']
    if not has(r'\b(?:fall|falls|fell|drop|drops|dropped|dropping|landing|lands|hit|hits|impact)\b',t) or not has(r'\b(?:break|breaks|broken|damage|damaged|safer|force|injury|crack|cracks|survive|remain intact|dangerous|danger|risk|riskier|safe|safer|harm|unsafe)\b',q):return None
    if not has(r'\b(?:which|less|more|better|worse|safer|compared)\b',q):return None
    if has(r'\b(?:different heights|different speeds|higher speed|lower speed|sharper|sharp edge|not the same)\b',t):return None
    ts,m=scan(t,{});w=world()[0];options=[]
    for x in m:
        d=w.get(x['concept'],{})
        if 'compliance' not in d:continue
        before=ts[max(0,x['start']-3):x['start']]
        if not set(before)&{'on','onto','or','versus','of','against','into','than','a','the','with'}:continue
        c=d['compliance'];surface=x['surface']
        if x['start']>0 and ts[x['start']-1] in ('soft','hard','padded','rigid'):
            mod=world()[1].get(ts[x['start']-1]);c=w[mod]['rank'];surface=ts[x['start']-1]+' '+surface
        if not any(y['name']==surface for y in options):options.append({'name':surface,'rank':c,'concept':x['concept']})
    # Unknown surface names may be compared if their compliance is explicit.
    for match in re.finditer(r'\b(soft|hard|padded|rigid) ([a-z]+)\b',t):
        mod,name=match.groups()
        if not any(o['name']==name or o['name'].endswith(' '+name) for o in options):
            options.append({'name':mod+' '+name,'rank':w[world()[1][mod]]['rank'],'concept':world()[1][mod]})
    if len(options)!=2 or options[0]['rank']==options[1]['rank']:return None
    harder,softer=sorted(options,key=lambda o:o['rank'])
    # Sorted low compliance -> hard, high -> soft.
    # Resolve whether the requested comparison increases a harmful outcome
    # or a protective outcome. Do not default an unrecognized polarity to safe.
    bad=r'(?:break|breaks|damage|damaged|harm|injury|crack|cracks|force|risk|danger|dangerous|unsafe)'
    good=r'(?:survive|remain intact|stay intact|safe|protection|cushioning)'
    up=r'(?:more|greater|higher|increased)'
    down=r'(?:less|lower|reduced|smaller)'
    directions=[]
    if has(r'\b'+up+r'\b.{0,40}\b'+bad+r'\b',q) or has(r'\b'+down+r'\b.{0,40}\b'+good+r'\b',q) or has(r'\b(?:worse|riskier|less safe)\b',q):directions.append(True)
    if has(r'\b'+down+r'\b.{0,40}\b'+bad+r'\b',q) or has(r'\b'+up+r'\b.{0,40}\b'+good+r'\b',q) or has(r'\b(?:safer|better protected)\b',q):directions.append(False)
    if len(set(directions))!=1:return None
    risky=directions[0]
    selected=harder if risky else softer
    text='The '+selected['name']+' is '+('more likely to cause damage' if risky else 'less likely to cause damage')+'. A more compliant surface can increase stopping distance or time, reducing peak impact force under otherwise similar conditions.'
    return answer('compliance-impact-comparison',text,evidence(harder['concept'],softer['concept'],'impact','soft','hard'),{'less_compliant':harder['name'],'more_compliant':softer['name']},['comparable object, fall height and impact geometry; ordinary cushioning'])

def mass(text,frame):
    t=text.casefold();q=frame['request']
    if not has(r'\b(?:heavier|lighter|weighs more|weighs less|greater mass|less mass|more mass|which weighs)\b',q):return None
    if not has(r'\b(?:identical|same size and material|equal empty weight|same empty weight|same container|otherwise identical|equal empty mass|same empty mass)\b',t):return None
    if not has(r'\b(?:full|filled|loaded)\b',t) or not has(r'\bempty\b',t) or has(r'\b(?:not identical|different (?:sizes|mass|weights|materials)|unequal)\b',t):return None
    ts,m=scan(t,{});w=world()[0]
    container=next((x for x in m if w.get(x['concept'],{}).get('type')=='container'),None)
    if not container:return None
    contents=[x for x in m if w.get(x['concept'],{}).get('added_mass')]
    if not contents or has(r'\b(?:helium|hydrogen gas|air|vacuum|floating|submerged)\b',t):return None
    if len({x['concept'] for x in contents})>1:return None
    c=contents[0];head=container['concept'];display=container['surface'];display=display[:-2] if display.endswith(('xes','ches','shes','sses')) else display.removesuffix('s');lighter=has(r'\b(?:lighter|weighs less|less mass)\b',q)
    text='The '+('empty' if lighter else 'full')+' '+display+' is '+('lighter' if lighter else 'heavier')+'. Both containers start with the same mass; the '+c['surface']+' adds positive mass to the filled one.'
    return answer('mass-addition-comparison',text,evidence(head,c['concept'],'mass','full','empty'),{'container':head,'added_material':c['concept'],'comparison':'empty versus filled'},['same empty container mass; measured under ordinary conditions'])

def barrier(text,frame):
    t=text.casefold();q=frame['request']
    if not has(r'\b(?:wet|soaked|damp|dry|water get in|liquid enter|water enter|leak)\b',q):return None
    if not has(r'\b(?:water|underwater|liquid|juice|oil)\b',t) or not has(r'\b(?:in|into|under|submerged|immersed|underwater|poured)\b',t):return None
    ts,m=scan(t,{});w=world()[0]
    container=next((x for x in m if w.get(x['concept'],{}).get('type')=='container'),None)
    if not container:return None
    if not has(r'\b(?:sealed|shut|closed|waterproof|watertight|impermeable)\b',t):return None
    # Explicit positive opening cannot be ignored; distinguish "without puncturing".
    open_text=re.sub(r"\b(?:without|not|never)\s+(?:puncturing|punctured|opening|opened|tearing|torn|breaking|broken)\b",'',t)
    if has(r'\b(?:open|unsealed|punctured|torn|leaking|porous|hole)\b',open_text):return None
    waterproof=has(r'\b(?:waterproof|watertight|impermeable)\b',t) and not has(r'\b(?:not|never) (?:waterproof|watertight|impermeable)\b',t)
    necessary=has(r'\b(?:necessarily|must|guaranteed|certainly)\b',q)
    if not waterproof and not necessary:
        return answer('conditional-boundary','It depends on whether the closed '+container['concept']+' is waterproof and its seal remains intact. A closure alone does not prove the material is impermeable.',evidence(container['concept'],'sealed','waterproof','wetness'),{'boundary':container['concept'],'permeability':'unknown'},['no certainty about waterproofing'])
    dry_query=has(r'\b(?:remain|stay|keep|kept|still|be) dry\b',q) and not has(r'\b(?:wet|soaked|damp)\b',q)
    if dry_query and not waterproof:
        return answer('conditional-boundary','Not necessarily. Remaining dry depends on an intact impermeable boundary; a sealed closure alone does not prove waterproofing.',evidence(container['concept'],'sealed','waterproof','wetness'),{'boundary':container['concept'],'permeability':'not established'},['no certainty about waterproofing'])
    text=('Yes, if intact' if dry_query else 'No'+(', not necessarily' if necessary else ''))+'. If the '+container['concept']+' and its seal are impermeable and remain intact, external water cannot reach its contents.'+(' A seal alone does not guarantee waterproofing.' if not waterproof else '')
    return answer('conditional-boundary',text,evidence(container['concept'],'sealed','waterproof','wetness','intact'),{'boundary':container['concept'],'permeability':'stated' if waterproof else 'not established'},['intact boundary at the stated immersion conditions'])

def dependency(text,frame):
    t=text.casefold();q=frame['request']
    if not has(r'\b(?:why|explanation|reason|because|happens|happen|cause|stop|stops|stopped)\b',q):return None
    if not has(r"\b(?:remove|removed|removing|unplugged|disconnected|runs out|ran out|run out|depleted|cut off|lost|loss|stops supplying|turned off)\b",t):return None
    if has(r'\b(?:backup|alternative supply|second battery|another battery|still connected|other source|charged capacitor|plugged in|connected to mains|wall outlet|wall socket|mains power|solar power|external power|additional supply|multiple sources)\b',t):return None
    if has(r'\b(?:not removed|never removed|without removing|not disconnected|not lost)\b',t):return None
    ts,m=scan(t,{});w=world()[0]
    devices=[x for x in m if w.get(x['concept'],{}).get('requires')]
    sources=[x for x in m if w.get(x['concept'],{}).get('provides')]
    pairs={(d['concept'],s['concept'],need) for d in devices for s in sources for need in w[d['concept']]['requires'] if need in w[s['concept']]['provides']}
    if len(pairs)!=1:return None
    device,source,need=next(iter(pairs))
    # Require an interruption to the source, not simply an unrelated noun.
    names=[x['surface'] for x in sources if x['concept']==source]
    if not any(has(r'\b'+re.escape(n)+r'\b.{0,38}\b(?:removed|depleted|disconnected|unplugged|runs out|ran out|run out|lost|cut off|turned off)\b',t) or has(r'\b(?:remove|removed|removing|disconnect|disconnected|unplug|unplugged|lose|lost|cut off)\b.{0,24}\b'+re.escape(n)+r'\b',t) for n in names):return None
    outputs=w[device].get('produces',[])
    effect=(' produce '+', '.join(outputs)) if outputs else ' operate'
    necessity=has(r'\b(?:necessarily|must|always|guaranteed)\b',q)
    prefix='Not necessarily. ' if necessity else ''
    explanation=('If that is its only supply, the '+device+' cannot normally'+effect+'.') if necessity else ('Removing that supply is a likely explanation: without another supply, the '+device+' cannot normally'+effect+'.')
    return answer('resource-dependency-interruption',prefix+'The '+source+' supplied '+need+' that the '+device+' requires. '+explanation,evidence(source,device,need,*outputs),{'provider':source,'required_resource':need,'dependent':device},['no alternative supply; ordinary functioning device'])

RULES=(thermal,impact,mass,barrier,dependency)

def world_answer(raw,frame):
    contenders=[r for f in RULES if (r:=f(raw,frame)) is not None]
    # Never choose silently among divergent rule conclusions.
    if len(contenders)>1 and len({r['text'] for r in contenders})>1:
        return dict(kind='Semantic reasoning',status='unknown',text='Several physical interpretations apply. I cannot establish which one answers the question.',evidence=[],semantic_trace=[])
    return contenders[0] if contenders else None

class Universal:
    """Intent analysis, definition lookup, proof candidates, native routing,
    and bounded retrieval for every unresolved substantive public question."""
    def __init__(self,reasoner):self.reasoner=reasoner
    def analyze(self,raw,state):return analyze(raw,state)
    def functional(self,raw,state,frame,engine,ctx=None):
        q=frame['request'];t=raw.casefold()
        if has(r"\b(?:not|never|cannot|no|without|unless)\b",q):return None
        # Direct relation query across any lexical entry, including learned
        # definitions. The target slot is derived from the requested operation.
        match=re.search(r'\b(?:what|which) (?:does|do|can|will) (.+?) (measure|detect|provide|prevent|produce|require|remove|protect against|enable|suppress|need|supply)(?:\b|$)',q)
        if match:
            a=ontology_name(clean(match[1]));op={'need':'requires','supply':'provides','protect against':'protects'}.get(match[2],match[2]+'s')
            ctx=ctx or {'remaining':0,'trace':[],'question':raw.casefold()}
            edges,defs=engine.graph([a],state,ctx)
            from .semantic_reasoning import Edge
            for x in (a,):
                w=world()[0].get(x,{})
                for rel in ('provides','requires','produces'):
                    for target in w.get(rel,[]):edges.append(Edge(x,rel,target,'local:world-concepts:'+x,w['definition']))
            found=[e for e in edges if e.subject==a and e.relation==op]
            if found:
                if any(e.source.startswith('https:') for e in found):return engine.result(found[:4],defs,ctx)
                targets=', '.join(dict.fromkeys(e.target for e in found))
                return answer('definition-functional-relation',a.capitalize()+' '+op.replace('protects','protects against')+' '+targets+'.',[e.source+' | '+e.quote for e in found],{'subject':a,'relation':op,'targets':targets})
        # For paraphrases of purpose/utility questions, search typed proofs
        # among identified concepts, not matching words in answers. The subject
        # must precede the circumstance, and conflicting proofs are withheld.
        if not has(r'\b(?:help|helps|helpful|useful|beneficial|protection|use|good|purpose|protect|protects)\b',q):return None
        if not ('cause' in frame['operations'] or 'identity' in frame['operations'] or 'possibility' in frame['operations']):return None
        ts,m=scan(raw,state)
        # Infer contiguous roles when lexical items are new. The action or
        # purpose marker separates the subject from its circumstance.
        roles=re.search(r'\b(?:why|how|what good) (?:is|are|would|does|could|can|will) (.+?) (?:helpful|useful|beneficial|good|helps?|protects?)(?: (?:for|in|when|if|during|against|from|with) (.+))$',q)
        if roles:
            terms=[ontology_name(clean(roles[1])),ontology_name(clean(roles[2]))]
            terms=[x for x in terms if concept(x)]
        else:
            terms=list(dict.fromkeys(ontology_name(x['surface']) for x in m if concept(ontology_name(x['surface'])) and (local_definition(ontology_name(x['surface']),state) or engine.web)))
        # Avoid looking up many incidental verbs online.
        terms=[x for x in terms if x not in ('help','helps','helpful','useful','beneficial','good','purpose','use','protect','protects','protection')][:5]
        if len(terms)<2:return None
        ctx=ctx or {'remaining':0,'trace':[],'question':raw.casefold()}
        edges,defs=engine.graph(terms,state,ctx)
        paths=[]
        for i,a in enumerate(terms):
            for b in terms[i+1:]:
                path=engine.prove(a,b,edges)
                if path:paths.append(path)
        distinct={tuple((e.subject,e.relation,e.target) for e in p):p for p in paths}
        if len(distinct)==1:return engine.result(next(iter(distinct.values())),defs,ctx)
        return None

    def local(self,raw,state,frame):
        if frame['intent']!='question':return None
        if raw.strip().casefold().startswith(('web research:','web read:')):return None
        from .scenario import solve as scenario_solve
        scenario=scenario_solve(raw)
        if scenario is not None:return scenario
        physical=world_answer(raw,frame)
        if physical:return physical
        local=copy(self.reasoner);local.web=False
        q=frame['request']
        # Protected/personal dictionary definitions retain priority. New
        # domain entries are consulted when that source does not define a term.
        m=re.fullmatch(r'(?:define|look up|what is|what are|meaning of) (.+)',q)
        if m and ' of ' not in m[1]:
            term=clean(m[1]);key=ontology_name(term)
            if term not in catalog(state.get('lessons',[])) and key in world()[0]:
                d=world()[0][key]
                return dict(kind='Semantic definition',status='recorded',text=d['definition'],evidence=evidence(key),semantic_trace=[])
        if DEFINITION.match(q) and q.startswith(('define ','look up ','what does ')):
            return None
        r=local.solve(q,state)
        if r and r.get('status') in ('supported','retrieved','recorded','disputed'):return r
        return self.functional(raw,state,frame,local)
    @staticmethod
    def native_complete(response,frame):
        if not response:return False
        kind=response.get('kind','');status=response.get('status','');text=response.get('text','').casefold()
        if frame['intent']!='question':return True
        if kind in ('Dictionary','Interpretation'):
            return 'definition' in frame['operations'] and not any(x in text for x in ('no definition','no local definition'))
        if status in ('disputed','mixed_sources','ambiguous','unavailable'):return True  # explicit native uncertainty has meaning
        if kind in ('Clarification','Unknown','Unavailable','Guide'):return False
        if status in ('unknown','withheld') or any(x in text for x in ('i have no facts','no matching fact','i don’t know','i don’t have evidence','no supported','i can’t interpret')):return False
        return True
    @staticmethod
    def public_question(raw,frame):
        # Personal or private context stays local. Explicit public requests are
        # handled by the existing direct public-access interface.
        return not has(r'\b(?:my|your|our|private|password|credential|address|phone|email|social security)\b',raw.casefold()) and frame['intent']=='question'
    def research(self,raw,state,frame):
        if raw.strip().casefold().startswith(('web read:','web research:','semantic:')):
            return self.reasoner.solve(raw,state)
        if not self.public_question(raw,frame):return None
        # The initial analyzer deliberately used local knowledge only. Resolve
        # missing public concepts individually now, reserving a relationship
        # lookup even if definitions are ambiguous or unavailable.
        ctx={'remaining':8,'trace':[],'question':raw.casefold()}
        initial=list(frame['unresolved_concepts'])
        frame['initial_unresolved_concepts']=initial
        attempted=[];resolved=set()
        for term in initial:
            if len(attempted)>=6 or ctx['remaining']<=2:break
            if not concept(term):continue
            attempted.append(term)
            defs=self.reasoner.get_def(term,state,ctx)
            if defs:
                frame['definitions'].append({'concept':term,'alternatives':[{'text':text,'source':src} for text,src in defs]})
                resolved.add(term)
        frame['unresolved_concepts']=[t for t in initial if t not in resolved]
        frame['definition_lookup_attempts']=attempted
        frame['definition_lookup_deferred']=[t for t in initial if t not in attempted]
        q=frame['request']
        purpose=has(r'\b(?:help|helps|useful|beneficial|protect|purpose|require|provide|measure)\b',q)
        if purpose:
            # Keep one request available for the relationship query.
            reserved=min(1,ctx['remaining'])
            ctx['remaining']-=reserved
            try:proven=self.functional(raw,state,frame,self.reasoner,ctx)
            finally:ctx['remaining']+=reserved
            if proven:return proven
            r=None
        else:
            # The direct grammar and generic planner share the same budget
            # and per-turn deduplication, including failed attempts.
            r=self.reasoner.solve(q,state,ctx=ctx,allow_generic=False)
            if r and r.get('status') in ('supported','retrieved','recorded','disputed'):
                # Direct typed answers retain their existing contract, but
                # available relational evidence can revisit lexical ambiguity.
                rows=[row for key,items in ctx.get('attempted',{}).items() if json.loads(key)[0]=='relation' for row in items]
                if rows:
                    from .compositional import select_context
                    select_context(self.reasoner,state,frame,ctx,rows,None,None)
                return r
            if r and (any(t.get('kind')=='relation' for t in ctx['trace']) or 'definition' in frame['operations']):return r
        terms=[x for x in frame['concepts'] if concept(x) and x not in STOP][:7]
        if len(terms)>=2:
            a=terms[0];b=' '.join(terms[1:])
            # Preserve relation words (e.g. "closest to the sun") if a
            # simple interrogative identifies a clear subject and predicate.
            m=re.fullmatch(r'(?:which|what|who) (.+?) (?:is|are|was|were) (.+)',q)
            if m and concept(clean(m[1])) and concept(clean(m[2])):
                a,b=clean(m[1]),clean(m[2])
            else:
                # Preserve the stated action and object rather than rewriting
                # them to lexical aliases in a short causal question.
                from .compositional import causal_query
                cause=causal_query(q)
                if cause:
                    subject,verb,modifier,patient=cause
                    a,b=subject,' '.join((verb,modifier,patient))
                else:
                    m=re.fullmatch(r'(?:why|how) (?:does|do|did|would|could|can|will) (?:a |an |the )?('+re.escape(a)+r') (.+)',q)
                    if m and concept(clean(m[2])):b=clean(m[2])
            if len(b)>79:b=b[:79].rsplit(' ',1)[0]
            records=self.reasoner.search('relation',a,b,ctx)
            if records:
                from .compositional import compose
                conclusion=compose(self.reasoner,state,frame,ctx,records,local_definition)
                if conclusion:return conclusion
                # Return supporting excerpts, not a fabricated proof or
                # claim of general comprehension. Retain article hashes.
                return dict(kind='Web research',status='retrieved',text='Retrieved evidence for the question (not a proven answer):\n'+'\n'.join(x['definition'] for x in records[:3]),evidence=[x['url']+' #sha256='+str(x.get('sha256','')) for x in records[:3]],semantic_trace=ctx['trace'])
            if ctx['trace']:return dict(kind='Semantic reasoning',status='unknown',text='I could not establish the answer. Public research: '+', '.join(str(x['status']) for x in ctx['trace'])+'.',evidence=[],semantic_trace=ctx['trace'])
        return r
    def finish(self,raw,state,frame,local,prior):
        if frame['intent']!='question':return prior
        if local:return local
        if self.native_complete(prior,frame):return prior
        r=self.research(raw,state,frame)
        if r:return r
        # Preserve native explicit uncertainty and conversational requests for
        # disambiguation, but never treat an unrelated dictionary gloss as an answer.
        if prior and prior.get('kind') not in ('Dictionary','Interpretation','Guide') and not prior.get('text','').startswith('Please ask a direct question such as'):return prior
        return dict(kind='Semantic reasoning',status='unknown',text='I identified the question concepts but could not establish a supported answer.',evidence=[],semantic_trace=[])
    def standalone(self,raw,state=None,native=None):
        state={} if state is None else state
        frame=self.analyze(raw,state);local=self.local(raw,state,frame)
        prior=native(raw,state) if native and not local else None
        r=self.finish(raw,state,frame,local,prior) or dict(kind='Semantic reasoning',status='unknown',text='No supported answer.',evidence=[])
        return dict(r,semantic_analysis=frame)
