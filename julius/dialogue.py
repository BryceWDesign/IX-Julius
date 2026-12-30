"""Native context, semantic frames, evidence, local learning and bounded reasoning."""
from copy import deepcopy
from pathlib import Path
import re
import sqlite3

from .core import require, fingerprint
from .dialogue_frames import parse,clean,entity,unit,READ_ONLY,PRONOUNS
from .dialogue_memory import (new,replay,append,active,event_evidence,focus,previous,
                              display,plural,MAX_ALIASES,MAX_PATTERNS)

HELP="""I can follow supported topics across turns. Try:
I have 12 apples. (send separately) I gave away 3. How many do I have left?
Alice owns a mug and a vase. The mug is in the pantry. Where is the mug? What about the vase?
The color of the mug is blue. Actually, the color of the mug is green. Why?
Learn a numeric pattern called sample. When the inputs are 2 and 5, the output is 9. Add at least four examples, then ask “What does it give for 12 and 6?”
Teach phrase: stock check = how many apples do I have?
Show conversation context · Undo last change · Cancel.
I use typed English frames, local evidence and explicit uncertainty; this is not unrestricted language generation."""


def answer(s,kind,text,evidence=None,status=None):
    evidence=list(dict.fromkeys(evidence or []))
    s['why']=' '.join(evidence)[:6000] if evidence else text
    result=dict(kind=kind,text=text)
    if evidence:result['evidence']=evidence[:30]
    if status:result['status']=status
    return result


def clarification(s,d,frame,field,options,prompt=None):
    opts=list(dict.fromkeys(options))
    if not opts:
        d['pending']=None
        return answer(s,'Clarification',prompt or 'Which subject do you mean? Please name it explicitly.',
                      ['No unambiguous grounded referent was available.'],'unknown')
    # No forced single answer where multiple options are plausible.
    d['pending']=dict(frame=deepcopy(frame),field=field,options=opts)
    labels=[display(v) for v in opts]
    return answer(s,'Clarification',prompt or ('Which do you mean: '+', '.join(labels[:-1])+' or '+labels[-1]+'?'),
                  ['I kept the competing interpretations instead of guessing.'],'ambiguous')


def resolve(s,d,frame,field,ref,allow_many=False):
    if ref not in PRONOUNS:return ref,None
    options=d['focus'] or ([s['subject']] if s.get('subject') else [])
    if ref in ('they','them','both') and allow_many and options:
        return options,None
    if len(options)==1:return options[0],None
    return None,clarification(s,d,frame,field,options)


def query_graph(knowledge,question):
    if knowledge is None:return None
    from .knowledge_store import read_state
    from .knowledge import query
    try:
        from .unified_store import SnapshotPart
        if isinstance(knowledge,SnapshotPart):
            require(knowledge.kind=='knowledge','snapshot part type')
            result=query(knowledge.state,question)
        else:
            result=query(read_state(knowledge),question)
    except (OSError,sqlite3.Error,ValueError,KeyError,TypeError,RecursionError):
        return dict(status='unavailable',text='The configured acquired-knowledge checkpoint is unavailable.',entries=[])
    return result if result['status']!='unknown' else None


def graph_evidence(result):
    if not result:return []
    if result['status']=='unavailable':return ['The configured knowledge checkpoint was unavailable; no source was consulted.']
    citations=[]
    for entry in result.get('entries',[]):
        for e in entry['evidence']:
            citations.append(f"Acquired source {e['source']}, line {e['line']} [{e['group']}].")
    return list(dict.fromkeys(citations))+['Acquired-knowledge agreement is not proof of truth.']


def graph_relation(knowledge,sub,slot):
    if slot=='location':
        r=query_graph(knowledge,'lookup '+sub)
        if not r or r['status']=='unavailable':return r
        entries=[e for e in r['entries'] if e['claim']['relation']=='located_in']
        if not entries:return None
        status='disputed' if any(e['status']=='disputed' for e in entries) else 'provisional' if any(e['status']=='provisional' for e in entries) else 'corroborated'
        return dict(status=status,entries=entries,text='; '.join(
            f"{display(sub)} {'is not' if not e['claim']['polarity'] else 'is'} located in {e['claim']['object']} [{e['status']}]"
            for e in entries))
    if slot.startswith('attribute:'):
        return query_graph(knowledge,'what is the '+slot[10:]+' of '+sub)
    return None


def local_relation(view,sub,slot):
    return view['relations'].get((sub,slot),{})


def relation_text(sub,slot,value):
    if slot=='location':return f'{display(sub).capitalize()} is at {display(value)}.'
    if slot=='owner':return f'{display(value).capitalize()} '+('own' if value=='@you' else 'owns')+f' {display(sub)}.'
    return f'The {slot[10:]} of {display(sub)} is {display(value)}.'


def property_answer(s,d,view,sub,slot,knowledge):
    values=local_relation(view,sub,slot)
    evidence=event_evidence(e for es in values.values() for e in es)
    acquired=graph_relation(knowledge,sub,slot)
    if len(values)>1:
        text=f'I have conflicting local reports for {display(sub)}: '+', '.join(display(v) for v in values)+'. Please correct the conflicting property.'
        status='disputed'
    elif values:
        text=relation_text(sub,slot,next(iter(values)))
        status='recorded'
    else:
        # Ordinary legacy color statements stay accessible, without rewriting them.
        if slot=='attribute:color':
            from .conversation import closure
            known,_=closure(s,sub)
            colors={'red','blue','green','yellow','black','white','orange','purple','pink','gray','grey','brown','violet','amber'}
            legacy=[(p,proof) for (p,y),proof in known.items() if y and p in colors and (p,False) not in known]
            if legacy:
                text='; '.join(relation_text(sub,slot,p) for p,_ in legacy)
                evidence.extend(x for _,proof in legacy for x in proof)
                status='recorded' if len(legacy)==1 else 'disputed'
            else:text='';status='unknown'
        else:text='';status='unknown'
    if acquired:
        text=(text+' Acquired knowledge (separate source): ' if text else 'Acquired knowledge: ')+acquired['text'].rstrip('.')+'.'
        evidence+=graph_evidence(acquired)
        if status=='unknown':status=acquired['status']
        else:status='mixed_sources'
    if not text:
        label='location' if slot=='location' else 'owner' if slot=='owner' else slot[10:]
        text=f'I don’t know the {label} of {display(sub)} yet.'
    return text,evidence,status


def type_answer(s,d,sub,prop,knowledge):
    from .conversation import describe,closure
    known,_=closure(s,sub)
    local=(prop,True) in known or (prop,False) in known
    text=describe(s,sub,prop)
    proof=[s['why']] if local else []
    acquired=query_graph(knowledge,'is '+sub+' a '+prop+'?')
    if acquired:
        text=(text+' Acquired knowledge (separate source): ' if local else 'Acquired knowledge: ')+acquired['text'].rstrip('.')+'.'
        proof+=graph_evidence(acquired)
        status='mixed_sources' if local else acquired['status']
    else:status=('disputed' if 'disputed' in text.casefold() or 'conflicting' in text.casefold() else 'recorded') if local else 'unknown'
    return text,proof,status


def capability_snapshot(path):
    if path is None:return [],14000,None,None
    from .expansion_store import read_state
    try:
        from .unified_store import SnapshotPart
        if isinstance(path,SnapshotPart):
            require(path.kind=='expansion','snapshot part type')
            state=path.state
        else:
            state=read_state(path)
        return state['library'],state['budget'],fingerprint(state['library']),None
    except (OSError,sqlite3.Error,ValueError,KeyError,TypeError,RecursionError):
        return [],14000,None,'The configured expansion checkpoint is unavailable; I used the native grammar.'


def current_pattern(s,d,view):
    name=d['active_pattern']
    if name not in view['patterns']:
        return None,None
    return name,view['patterns'][name]


def execute(s,d,f,raw,turn,knowledge=None,capabilities=None):
    intent=f['intent'];view=replay(d)
    if intent=='invalid':return answer(s,'Clarification',f['reason'],status='unknown')
    if intent=='help':return answer(s,'Guide',HELP)
    if intent=='why':
        return dict(kind='Evidence',text=s.get('why') or 'Ask me about an observation or conclusion first.')
    if intent=='cancel':
        d['pending']=None;s['mode']='';s.pop('pending',None)
        return answer(s,'Dialogue','Cancelled the pending question. Recorded observations remain.')
    if intent=='context':
        accounts=', '.join(display(a)+' / '+u for a,u in view['accounts']) or 'none'
        patterns=', '.join(view['patterns']) or 'none'
        refs=', '.join(map(display,d['focus'])) or 'none'
        return answer(s,'Context',f'Current references: {refs}. Inventories: {accounts}. Numeric patterns: {patterns}. Active numeric pattern: {d["active_pattern"] or "none"}.')
    if intent=='back':
        t=previous(d)
        return answer(s,'Context','Resumed '+t['kind']+' topic: '+', '.join(map(display,t['focus']))+
                      (f'; numeric pattern {t["pattern"]}' if t['pattern'] else '')+'.' if t else 'There is no previous native dialogue topic.')
    if intent=='undo':
        events=active(d)
        if not events:return answer(s,'Memory','There are no new dialogue observations to undo.')
        last_turn=events[-1]['turn']
        reverted=[e for e in events if e['turn']==last_turn]
        d['undone'].extend(e['id'] for e in reverted);d['pending']=None;d['last_query']=None
        if d['active_pattern'] not in replay(d)['patterns']:d['active_pattern']=None
        return answer(s,'Correction','Undid the most recent native dialogue observation(s). Their transcript remains.',
                      event_evidence(reverted),'recorded')
    if intent=='phrases':
        return answer(s,'Vocabulary','\n'.join(f'{k} → {v["target"]}' for k,v in d['aliases'].items()) or 'No learned question phrases yet.')
    if intent=='forget_phrase':
        old=d['aliases'].pop(f['alias'],None)
        return answer(s,'Vocabulary','Removed the learned phrase.' if old else 'No such learned phrase.')
    if intent=='teach_phrase':
        alias=f['alias'].strip();target=f['target'];compiled=parse(target)
        reserved=re.match(r'^(?:hi|hello|hey|new|my|help|why|show|forget|correct|teach|remember|actually|interpret|context|speaker|define|look up|meaning|what|who|where|is|can|could|does|how|run|plan|knowledge|ask|predict|investigate|repair|learn|cancel|stop|copy|clear|undo|choose|vocabulary|english|concept)\b',alias)
        if (not compiled or compiled['intent'] not in READ_ONLY or reserved or parse(alias) or
                not re.fullmatch(r"[a-z][a-z0-9' -]{1,63}",alias) or len(alias.split())<2):
            return answer(s,'Clarification','Teach a new short phrase for a supported read-only question. Existing commands and memory-changing phrases cannot be replaced.')
        if alias in d['aliases'] and not f['replace']:
            return answer(s,'Conflict','That phrase already has a meaning. Use “Replace phrase: ... = ...” to revise it.')
        require(alias in d['aliases'] or len(d['aliases'])<MAX_ALIASES,'phrase capacity')
        d['aliases'][alias]=dict(frame=compiled,target=target,turn=turn)
        return answer(s,'Vocabulary',f'Learned “{alias}” as a question meaning “{target}”.',
                      [f'Turn {turn}: you explicitly taught this question phrase.'],'recorded')

    if intent=='followup':
        if not d['last_query']:return answer(s,'Clarification','What question should I apply to that subject?')
        ref=f['subject'];f=deepcopy(d['last_query'])
        intent=f['intent']
        if intent=='quantity':
            u=unit(ref)
            if not u:return answer(s,'Clarification','Which inventory item do you mean?')
            f['unit']=u
        elif intent=='summary':f['subjects']=[ref]
        else:f['subject']=ref
    if intent=='relation_set':
        resolved=[]
        for ref in f['subjects']:
            sub,blocked=resolve(s,d,f,'subjects',ref)
            if blocked:return blocked
            resolved.append(sub)
        value,blocked=resolve(s,d,f,'value',f['value'])
        if blocked:return blocked
        if f['slot'] in ('owner','location') and value in resolved:
            return answer(s,'Clarification','The item and its owner or location must be distinct.')
        f=dict(f,subjects=resolved,value=value)
        append(d,f,turn,raw)
        current=replay(d)
        focus(d,resolved,'relation')
        text=[];evidence=[];disputed=False
        for sub in resolved:
            values=local_relation(current,sub,f['slot'])
            evidence+=event_evidence(e for v in values.values() for e in v)
            if len(values)>1:
                disputed=True;text.append(f'Conflicting reports for {display(sub)}: '+', '.join(map(display,values))+'. Use “Actually, ...” to correct the property.')
            else:text.append(relation_text(sub,f['slot'],value))
        return answer(s,'Conflict' if disputed else 'Correction' if f['replace'] else 'Memory',
                      ' '.join(text),evidence,'disputed' if disputed else 'recorded')

    if intent in ('location','owner','property','type','owned'):
        sub,blocked=resolve(s,d,f,'subject',f['subject'],allow_many=intent in ('location','owner','property','type'))
        if blocked:return blocked
        subjects=sub if isinstance(sub,list) else [sub]
        text=[];evidence=[];statuses=[]
        for ref in subjects:
            if intent=='type':
                t,e,status=type_answer(s,d,ref,f['prop'],knowledge)
            elif intent=='owned':
                owned=[];contested=[]
                for (name,slot),values in view['relations'].items():
                    if slot=='owner' and ref in values:
                        (owned if len(values)==1 else contested).append(name)
                        evidence+=event_evidence(x for es in values.values() for x in es)
                t=(display(ref).capitalize()+' owns '+', '.join(owned)+'.' if owned else
                   'I have no uncontested belongings recorded for '+display(ref)+'.')
                if contested:t+=' Disputed ownership: '+', '.join(contested)+'.'
                e=[];status='disputed' if contested else 'recorded' if owned else 'unknown'
            else:t,e,status=property_answer(s,d,view,ref,f['slot'],knowledge)
            text.append(t);evidence.extend(e);statuses.append(status)
        focus(d,subjects,'question')
        d['last_query']=dict(f,subject=subjects[0])
        status=statuses[0] if len(set(statuses))==1 else 'mixed'
        return answer(s,'Inference' if intent=='type' else 'Answer',' '.join(text),evidence,status)
    if intent=='summary':
        subjects=[]
        for ref in f['subjects']:
            sub,blocked=resolve(s,d,f,'subjects',ref,allow_many=True)
            if blocked:return blocked
            subjects.extend(sub if isinstance(sub,list) else [sub])
        text=[];evidence=[]
        for sub in subjects:
            items=[]
            for (name,slot),values in view['relations'].items():
                if name==sub:
                    t,e,_=property_answer(s,d,view,sub,slot,knowledge)
                    items.append(t);evidence+=e
            from .conversation import closure
            known,_=closure(s,sub)
            if known:
                from .conversation import describe
                items.append(describe(s,sub));evidence.append(s['why'])
            if not items:
                acquired=query_graph(knowledge,'lookup '+sub)
                if acquired:items.append('Acquired knowledge: '+acquired['text']+'.');evidence+=graph_evidence(acquired)
            text.append(' '.join(items) or 'No grounded report about '+display(sub)+'.')
        focus(d,subjects,'summary')
        d['last_query']=dict(intent='summary',subjects=subjects)
        return answer(s,'Recall','\n'.join(text),evidence,'recorded' if evidence else 'unknown')

    if intent.startswith('quantity'):
        if intent=='quantity_correct':
            recent=next((e for e in reversed(active(d)) if e['frame']['intent']=='quantity_delta'),None)
            if not recent:return answer(s,'Clarification','Which inventory change should I correct? None has been recorded.')
            key=(recent['frame']['owner'],recent['frame']['unit'])
            account=view['accounts'].get(key)
            old=next((delta for i,delta in account['deltas'] if i==recent['id']),None) if account else None
            if old is None:return answer(s,'Clarification','That change is no longer in the current inventory. State a new starting quantity.')
            n=f['amount'];require(0<=n<=1_000_000,'quantity amount')
            value=n*recent["frame"]["sign"]
            if not 0<=account['total']+value-old<=1_000_000:return answer(s,'Clarification','That correction makes the quantity invalid.')
            append(d,dict(f,event=recent['id']),turn,raw)
            account=replay(d)['accounts'][key]
            focus(d,[key[0]],'inventory')
            return answer(s,'Correction',f'Corrected the last change. {account["total"]} {plural(key[1],account["total"])} remain.',
                          event_evidence(account['evidence']),'recorded')
        owner,blocked=resolve(s,d,f,'owner',f['owner'])
        if blocked:return blocked
        keys=[k for k in view['accounts'] if k[0]==owner]
        u=f.get('unit')
        if u is None:
            options=[k[1] for k in keys]
            if len(options)==1:u=options[0]
            else:return clarification(s,d,dict(f,owner=owner),'unit',options,
                                      'Which inventory item do you mean?'+(' '+', '.join(options)+'.' if options else ' State a starting quantity first.'))
        key=(owner,u);a=view['accounts'].get(key)
        if intent=='quantity':
            focus(d,[owner],'inventory')
            d['last_query']=dict(intent='quantity',owner=owner,unit=u)
            if a is None:return answer(s,'Unknown','I don’t have a starting quantity for '+display(owner)+' / '+u+'.',status='unknown')
        else:
            n=f['amount'];require(0<=n<=1_000_000,'quantity amount')
            if intent=='quantity_set':
                if a and a['total']!=n and not f['replace']:
                    return answer(s,'Conflict','A different quantity is already recorded. Use “Actually, I have '+str(n)+' '+plural(u,n)+'” to explicitly replace it.',event_evidence(a['evidence']),'disputed')
            else:
                if a is None:return answer(s,'Clarification','What was the starting quantity of '+u+'?',status='unknown')
                if not 0<=a['total']+f['sign']*n<=1_000_000:return answer(s,'Clarification','That change would make the recorded inventory invalid; I did not apply it.',event_evidence(a['evidence']),'unknown')
            append(d,dict(f,owner=owner,unit=u),turn,raw);a=replay(d)['accounts'][key]
            focus(d,[owner],'inventory')
        total=a['total']
        return answer(s,'Quantity',f'{display(owner).capitalize()} '+('have' if owner=='@you' else 'has')+f' {total} {plural(u,total)}.',
                      event_evidence(a['evidence']),'recorded')

    if intent=='pattern_start':
        name=f['name']
        if name not in view['patterns']:
            require(len(view['patterns'])<MAX_PATTERNS,'pattern capacity')
            append(d,f,turn,raw)
        d['active_pattern']=name;focus(d,[name],'numeric pattern')
        return answer(s,'Pattern','Working on numeric pattern “'+name+'”. Give at least four labeled examples, one at a time.')
    if intent=='pattern_open':
        if f['name'] not in view['patterns']:return answer(s,'Unknown','No numeric pattern called '+f['name']+'.',status='unknown')
        d['active_pattern']=f['name'];focus(d,[f['name']],'numeric pattern')
        return answer(s,'Pattern','Resumed numeric pattern “'+f['name']+'”.')
    if intent=='patterns':
        return answer(s,'Memory',', '.join(view['patterns']) or 'No named numeric patterns.')
    if intent in ('observation','predict','pattern_examples'):
        name,p=current_pattern(s,d,view)
        if not p:return answer(s,'Clarification','Which numeric pattern? Start with “Learn a numeric pattern called sample”.')
        if intent=='pattern_examples':
            lines=[str(list(x))+' → '+', '.join(map(str,ys)) for x,ys in p['rows'].items()]
            return answer(s,'Memory',name+': '+('; '.join(lines) or 'no examples.'))
        x=f['x'];arity=p['arity']
        if arity is not None and len(x)!=arity:
            return answer(s,'Clarification',f'This pattern has {arity} inputs; I did not change or query it with a different arity.')
        if intent=='observation':
            key=tuple(x)
            if key not in p['rows']:require(len(p['rows'])<64,'pattern example capacity')
            append(d,dict(f,name=name),turn,raw);p=replay(d)['patterns'][name]
            focus(d,[name],'numeric pattern')
            es=event_evidence(e for v in p['rows'][key].values() for e in v)
            if len(p['rows'][key])>1:
                return answer(s,'Conflict','That input has conflicting outputs. Use “Correct when the inputs are ... the output is ...”.',es,'disputed')
            return answer(s,'Learning',f'Recorded {x} → {f["y"]}. {len(p["rows"])} distinct inputs in {name}.',es,'recorded')
        if any(len(v)>1 for v in p['rows'].values()):
            return answer(s,'Conflict','This pattern has contradictory observations. Correct them before I predict.',status='disputed')
        if len(p['rows'])<4:
            return answer(s,'Clarification',f'I have {len(p["rows"])} examples. Please provide at least four distinct inputs before prediction.',status='unknown')
        from .expansion_programs import solve,predict,candidate
        lib,budget,anchor,warning=capability_snapshot(capabilities)
        rows=[[list(q),next(iter(ys))] for q,ys in p['rows'].items()]
        result=solve('numeric',[len(x)],rows,lib,'adaptive' if lib else 'native',budget)
        y=predict('numeric',result['models'],x)
        proof=event_evidence(e for v in p['rows'].values() for es in v.values() for e in es)
        proof.append(f'Search: {result["stage"]}, {result["tested"]} tested candidates, {len(result["models"])} matching programs. Bounded consensus, not proof or calibrated confidence.')
        if anchor:proof.append('Pinned read-only capability library for this prediction: '+anchor+'.')
        if warning:proof.append(warning)
        if result['models']:proof.append('Representative matching program: '+str(candidate('numeric',result['models']))+'.')
        focus(d,[name],'numeric pattern')
        if y is None:return answer(s,'Uncertain','I can’t determine a unique output for '+str(x)+'. More informative examples may help.',proof,'withheld')
        return answer(s,'Prediction',f'For {x}, I predict {y}.',proof,'predicted')
    return None


def choice(d,text):
    p=d.get('pending')
    if not p:return None
    t=clean(text).rstrip(' .?!')
    options=p['options']
    indices={'first':0,'second':1,'third':2,'fourth':3,'1':0,'2':1,'3':2,'4':3}
    t=re.sub(r'^(?:i mean |i meant )?(?:the )?','',t)
    if t in indices and indices[t]<len(options):v=options[indices[t]]
    else:
        v=next((v for v in options if t==display(v) or (p['field']=='unit' and unit(t)==v)),None)
    if v is None:return None
    f=deepcopy(p['frame'])
    if p['field']=='subjects':
        f['subjects']=[v if q in PRONOUNS else q for q in f['subjects']]
    else:f[p['field']]=v
    d['pending']=None
    return f


def converse(state,raw,turn,legacy,knowledge=None,capabilities=None,classic=False):
    """One user turn; legacy remains the unchanged control and fallback."""
    require(type(raw) is str and 0<len(raw.strip())<=600,'message length')
    if classic:return legacy(state,raw)
    d=state.setdefault('dialogue',new())
    t=clean(raw).rstrip(' .?!')
    frame=choice(d,raw)
    if not frame:frame=parse(raw)
    if frame and frame['intent'] in ('why','context','help'):return execute(state,d,frame,raw,turn,knowledge,capabilities)
    if d.get('pending') and frame:d['pending']=None
    if not frame and t in d['aliases']:
        frame=deepcopy(d['aliases'][t]['frame'])
        learned=d['aliases'][t]
        d['pending']=None
        result=execute(state,d,frame,raw,turn,knowledge,capabilities)
        if result:
            e=f'Question phrase taught on turn {learned["turn"]}: {t} → {learned["target"]}.'
            result.setdefault('evidence',[]).append(e);state['why']=(state.get('why','')+' '+e)[:6000]
            return result
    if not frame and re.match(r'^(?:i (?:think|believe|guess|suspect)|perhaps|maybe|suppose|pretend|imagine|ignore|assume)\b',t) and re.search(r'\b(?:owns|own|has|have|is (?:in|inside|located|owned|stored|at|on|under))\b',t):
        return answer(state,'Clarification','Is that a definite observation, a hypothesis, or a request? I did not add it to the dialogue memory.',status='unknown')
    if frame:
        # Preserve the classic single-subject recall and type path unless the
        # new discourse or an explicit knowledge source adds information.
        if frame['intent']=='summary' and len(frame['subjects'])==1 and not replay(d)['relations'] and knowledge is None:
            frame=None
        if frame and frame['intent']=='type' and knowledge is None and not d['focus']:
            # The classic reasoner has its own proof engine and exact text.
            frame=None
    if frame:
        result=execute(state,d,frame,raw,turn,knowledge,capabilities)
        if result:return result
    # A previously asked clarification is not answered by arbitrary unrelated text.
    if d.get('pending'):
        if re.fullmatch(r'[a-z][a-z0-9 -]{0,48}',t) and len(t.split())<=3:
            return answer(state,'Clarification','Please choose one of: '+', '.join(map(display,d['pending']['options']))+'. Or say cancel.',status='ambiguous')
        d['pending']=None
    result=legacy(state,raw)
    if state.get('subject') and result['kind'] in ('Memory','Inference','Recall'):
        focus(d,[state['subject']],'classic facts')
    return result
