"""Translate supported English requests into bounded local tasks, retaining evidence."""
from copy import deepcopy
import re

from . import constraints, language, quantities, scenes
from .concepts import Model
from .core import ContractError

WORD=r'[a-z][a-z-]{0,30}'
HELP="""Try one problem per message.

I had 23 tokens and spent eight. How many remain?
Sia is older than Al. Al is older than Ren. Who is youngest?
I put a pin in a case. I moved the case to the attic. Where is the pin?
A tall jar hums. A tall pot hums. A short jar rattles. A short pot rattles. What does a tall box do?

Ask Why? after an answer. Clear scene removes the current spatial model. See ENGLISH.md for supported constructions and limits."""


def pattern(s,t):
    """Use aligned noun-phrase positions as fields. The output labels come from examples."""
    parts=re.split(r'[.;] +',t)
    q=re.fullmatch(r'(?:if [^,]{1,80}, )?(?:what (?:does|will|would) |how (?:does|will|would) )(?:a |an |the )?([a-z -]+) (?:do|behave|produce|output)',parts[-1])
    if not q:
        return None
    slots=q[1].split()
    if not 1<=len(slots)<=6 or not all(re.fullmatch(WORD,w) for w in slots):
        return None
    def fields(values):
        return {'slot'+str(i):v for i,v in enumerate(values,1)}
    if len(parts)==1:
        saved=s.get('induction')
        if not saved or len(saved['rows'][0][0])!=len(slots):
            return None
        data=saved
    else:
        labels=[]
        rows=[]
        for line in parts[:-1]:
            words=re.sub(r'^(a|an|the) ','',line).split()
            if not len(slots)<len(words)<=len(slots)+4 or not all(re.fullmatch(WORD,w) for w in words):
                return None
            outcome=' '.join(words[len(slots):])
            if outcome not in labels:
                labels.append(outcome)
            rows.append([fields(words[:len(slots)]),'label'+str(labels.index(outcome))])
        data=dict(rows=rows,labels=labels)
    model=Model(data['rows'])
    values=fields(slots)
    # Reuse only where the question shares some descriptive vocabulary.
    if len(parts)==1 and not any(v in model.values[k] for k,v in values.items()):
        return None
    result=model.predict(values)
    s['induction']=data
    if result['answer'] is None:
        probe=model.probe()
        prompt=' What happens for “'+' '.join(probe['fields'].values())+'”?' if probe else ''
        return 'Clarification','I cannot settle on one outcome.'+prompt,result['reason']+'. I used the ordered words in each example as properties.'
    label=data['labels'][int(result['answer'][5:])]
    if 'row' in result:
        why='The same input occurs in example '+str(result['row'])+'.'
    else:
        why='Assuming the same pattern continues. '
        for e in result['evidence'][:6]:
            terms=[values[k] for k in e['rule'].split(' & ')]
            why+=', '.join(terms)+' predicts “'+label+'” in examples '+', '.join(map(str,e['rows']))+'. '
    return 'Pattern','The '+' '.join(slots)+' '+label+'.',why.strip()


def category(s,t):
    """Normalize membership clauses and consult Julius's original proof engine."""
    from .conversation import describe,term
    parts=re.split(r'[.;] +',t)
    question=re.fullmatch(r'is ('+WORD+r') (.+)',parts[-1])
    if question:
        parts.pop()
    if not question and len(parts)!=1:
        return None
    if not parts or (len(parts)==1 and not question and
                     not re.search(r' belongs to |^all ',t)):
        return None
    temp=deepcopy(s)
    previous=s.get('class_topic')
    for part in parts:
        member=re.fullmatch('('+WORD+r') belongs to (?:the |a |an )?(?:group called |class called )?('+WORD+r')(?: family| group| class)?',part)
        rule=re.fullmatch(r'(?:all|every|each) (.+?) (?:are|is) (not )?((?:(?:a|an) )?'+WORD+r')',part)
        fact=re.fullmatch('('+WORD+r') is (not )?((?:(?:a|an) )?'+WORD+')',part)
        if member:
            previous=member[2]
            key,entry='facts',[member[1],previous,True]
        elif rule:
            group=rule[1]
            if group in ('members of that family','members of that group','of them'):
                if not previous:
                    return 'Clarification','Which group do you mean?','No group was named.'
                group=previous
            if not re.fullmatch(WORD,group):
                return None
            key,entry='rules',[group,term(rule[3]),not rule[2]]
        elif fact:
            key,entry='facts',[fact[1],term(fact[3]),not fact[2]]
        else:
            return None
        if entry not in temp[key]:
            if len(temp[key])>=(64 if key=='rules' else 128):
                return 'Clarification','The fact or rule limit has been reached.','No changes made.'
            temp[key].append(entry)
    if question:
        if question[2].startswith('not '):
            return 'Clarification','Ask about the positive property.','I report negative evidence separately.'
        result=describe(temp,question[1],term(question[2]))
        return 'Inference',result,temp['why']+' I treated the premises in this question as temporary.'
    s['class_topic']=previous
    s[key]=temp[key]
    return 'Memory','Recorded '+entry[0]+' → '+('' if entry[2] else 'not ')+entry[1]+'.','You supplied the membership or rule.'


def dialogue(s,t):
    if t.startswith(('i mean ','i meant ','by that i mean ')) and s.get('utterance'):
        s['context']=t
        kind,answer=language.explain(s,s['utterance'],learn=False)
        return kind,answer,s['why']
    m=re.fullmatch(r'which ('+WORD+r') did i mean',t)
    if m and s.get('utterance'):
        for g in language.analyze(s,s['utterance']):
            if g['word']==m[1]:
                kind,answer=language.explain(s,s['utterance'],learn=False)
                return kind,answer,s['why']
    request=re.search(r'(?:asks?|asked|says?|said)[, ]+["“]?(?:can|could|would|will) you (?:please )?([^?"”]+)\?',t)
    if request and re.search(r'\b(?:want|asking|request|mean)\b',t[request.end():]):
        return 'Request','They are likely asking you to '+request[1]+'.','I interpreted the quoted question as a polite request. Tone and context could change this.'
    if (re.search(r'\b(?:each time|every time|whenever|always when)\b',t)
            and re.search(r'\b(?:cause|causes|caused|prove)\b',t)):
        return ('Causal reasoning','That observation alone does not establish causation. Compare similar cases with and without the suspected cause.',
                'Seeing events together also fits a shared cause or a reversed direction.')
    pronoun=re.fullmatch('('+WORD+r') .+? (?:for|to|with) ('+WORD+r')\. (she|he|they) (.+)\. who (.+)',t)
    if pronoun and pronoun[4]==pronoun[5] and pronoun[1]!=pronoun[2]:
        s['reference_question']=f'Does “{pronoun[3]}” refer to {pronoun[1].capitalize()} or {pronoun[2].capitalize()}?'
        return 'Clarification',s['reference_question'],'The sentence does not uniquely identify the person.'
    if 'reference_question' in s and re.search(r'what (?:detail|information|else) (?:do|would) you need',t):
        return 'Clarification',s['reference_question'],'I need the pronoun referent.'
    return None


def affect(s,t):
    """Explicit reports outrank lexical sentiment. Event readings are tentative."""
    feeling=re.match(r'(?:no,? |actually,? )?i (?:am|feel) (?:really |genuinely |very )?(proud|glad|happy|sad|upset|annoyed|angry|disappointed)\b',t)
    if feeling and ('event' in s or t.startswith(('no','actually'))):
        s['feeling']=feeling[1]
        return 'Correction','You said you feel '+feeling[1]+'. I will use that description.','Your explicit statement takes priority over my interpretation.'
    if t in ('how do i feel','how am i feeling') and s.get('feeling'):
        return 'Recall','You said you feel '+s['feeling']+'.','You explicitly reported this feeling.'
    recall=re.fullmatch(r'what did (.+) (?:do|achieve|accomplish)',t)
    if recall and s.get('event') and recall[1]==s['event'][0]:
        return 'Recall',s['event'][0].capitalize()+' '+s['event'][1]+'.','This is the event you described.'
    m=re.fullmatch(r'(great|wonderful|fantastic|excellent|perfect)[.! ,]+(.+?)(?:[.!] (?:am i|do i|was i|how do i) .+)?',t)
    if not m:
        return None
    event=m[2]
    action=re.fullmatch(r'(.+?) ((?:broke|won|lost|passed|failed|beat|shattered|set|crashed|missed|dropped|ruined)(?: .*)?)',event)
    if not action:
        return None
    subject,verb=action.groups()
    success=re.search(r'^(?:won|passed|beat|set)\b',verb) or re.search(r'^(?:broke|shattered) .{0,48}\brecords?\b',verb)
    s['event']=[subject,verb]
    s.pop('feeling',None)
    text=('That sounds like genuine praise. You may be pleased or proud.' if success else
          'That sounds frustrating. The praise may be ironic.')
    why='I read “'+verb+'” as '+('an achievement' if success else 'a setback')+'. This is a language rule. I cannot infer your feelings with certainty.'
    return 'Tone',text,why


def instruction(raw):
    m=re.fullmatch(r'(?:reply|respond|answer|return|give me)(?: with)? (?:only |just )?(?:the )?(first|second|third|last) (?:word|item)(?: in| of| from)?(?: this| the)?(?: list)?\s*:\s*(.+)',raw.rstrip(' .!?'),re.I)
    if not m:
        return None
    words=[x.strip() for x in m[2].split(',')] if ',' in m[2] else m[2].split()
    index={'first':0,'second':1,'third':2,'last':-1}[m[1].lower()]
    if len(words)<=index or not all(words):
        return 'Clarification','Please provide a complete list.','The requested position is missing.'
    return 'Selection',words[index],'I selected the '+m[1].lower()+' entry from '+str(len(words))+' items.'


def interpret(state, raw):
    t=raw.lower().rstrip(' .?!')
    if t=='english help':
        return 'Guide',HELP,'These examples use the built-in English grammar.'
    if t=='clear scene' and not raw.endswith('?'):
        for key in ('scene','event','feeling','reference_question','induction','class_topic'):
            state.pop(key,None)
        return 'Scene','Cleared the narrative and recent example pattern.','Stored facts, named concepts and transcripts are separate.'
    if re.match(r'^(?:plan|speaker|context|interpret|teach meaning):|^(?:remember|forget|correct|teach|what if) ',t):
        return None
    if raw.endswith('?'):
        last=re.split(r'[.!?;] +',t)[-1]
        if (scenes.REPORT.fullmatch(last) or scenes.MOVE.fullmatch(last) or scenes.AWAY.fullmatch(last)
                or re.fullmatch(r'(?!who )'+WORD+r' (leaves|left|returns|returned|goes away|went away)',last)
                or re.match(r'^(?:[a-z]+ belongs to |all )',last)):
            return 'Clarification','Are you describing a fact or asking about one?','I did not record the statement.'
    try:
        return (instruction(raw) or quantities.solve(t) or pattern(state,t) or
                constraints.solve(t) or scenes.ordering(t) or scenes.narrative(state,t) or category(state,t) or
                dialogue(state,t) or affect(state,t))
    except ContractError as error:
        return 'Clarification','I could not validate that input.',str(error)
